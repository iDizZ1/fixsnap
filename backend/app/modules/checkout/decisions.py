"""Независимые позиции участников по конкретному отправленному кадру."""

from uuid import uuid4

from app.core.exceptions import (
    BusinessValidationError,
    ConflictError,
    NotFoundError,
    PermissionDeniedError,
)
from app.modules.checkout.config import settings
from app.modules.checkout.models import CheckoutEvent, CheckoutFinding
from app.modules.checkout.state import NotReady, lookup, require
from app.modules.maintenance.models import ItemObservation
from app.modules.media.exceptions import MediaQuotaError

TERMINAL = {"AGREED", "DISAGREEMENT"}


class ProposalConflict(ConflictError):
    code = "CHECKOUT_PROPOSAL_CONFLICT"
    default_message = "Предложение изменилось"


def reviewed(state, task, photo, findings, body, position):
    if any(f.state not in TERMINAL for f in findings):
        raise NotReady()
    if task.kind == "NO_BASELINE":
        allowed = {"CURRENT_ONLY"}
    elif photo.capture_kind == "CONTEXT":
        allowed = {"NOT_COMPARABLE"}
    else:
        allowed = {"NOT_COMPARABLE", "CHANGES_REVIEWED" if findings else "NO_CHANGE"}
    if body.result not in allowed:
        raise BusinessValidationError("Результат не соответствует паре снимков")
    if state.role == "OWNER":
        task.owner_review = position
    else:
        task.tenant_review = position


def change(state, action, body, task_id, finding_id):
    finding = lookup(state.findings, finding_id) if finding_id else None
    task = lookup(state.tasks, finding.task_id if finding else task_id)
    if (action == "PROPOSAL" and state.role != "OWNER"
            or action == "RESPOND" and state.role != "TENANT"):
        raise PermissionDeniedError()
    state.check(body.expected_version)
    require(state.lifecycle == "CHECKOUT" and state.obj.status == "IN_REVIEW")
    photo = state.current[task.id]
    require(photo.sealed_at)
    if finding:
        require(finding.photo_id == photo.id and finding.state != "SUPERSEDED")
    findings = [f for f in state.findings.values() if f.photo_id == photo.id]
    event_id = uuid4()
    position = dict(**body.model_dump(mode="json", exclude={"expected_version"}),
                    event_id=str(event_id), actor_id=str(state.actor),
                    occurred_at=state.now.isoformat(), generation=task.capture_generation)
    ref = getattr(body, "history_ref", None)
    if ref:
        repair = state.db.get(ItemObservation, ref.id)
        if not repair or repair.inventory_item_id != task.item_id or repair.kind != "REPAIR_RESULT":
            raise NotFoundError()
    if action != "REVIEWED":
        task.owner_review = task.tenant_review = None
    if action == "REVIEWED":
        reviewed(state, task, photo, findings, body, position)
    elif action == "FINDING":
        if len(findings) >= settings().max_findings_per_task:
            raise MediaQuotaError()
        finding = CheckoutFinding(
            id=uuid4(), checkout_id=state.obj.id, task_id=task.id,
            capture_generation=task.capture_generation, photo_id=photo.id,
            created_by_user_id=state.actor, description=body.description,
            observed_condition=body.observed_condition, state="PENDING_OWNER",
        )
        state.db.add(finding)
    elif action == "PROPOSAL":
        require(finding.state in ("PENDING_OWNER", "PENDING_TENANT", "DISPUTED"))
        if finding.owner_position and not body.change_reason:
            raise BusinessValidationError("Укажите причину изменения")
        finding.proposal_event_id = event_id
        finding.owner_position, finding.tenant_position = position, None
        finding.state = "PENDING_TENANT"
    elif action == "RESPOND":
        require(finding.state == "PENDING_TENANT")
        if finding.proposal_event_id != body.proposal_event_id:
            raise ProposalConflict()
        if body.decision == "AGREE":
            owner = finding.owner_position
            position.update(classification=owner["classification"],
                            proposed_minor=owner["deduction_minor"],
                            history_ref=owner["history_ref"])
            finding.state = "AGREED"
        else:
            finding.state = "DISPUTED"
        finding.tenant_position = position
    elif action == "REOPEN":
        require(finding.state in TERMINAL)
        finding.owner_position = finding.tenant_position = None
        finding.proposal_event_id = finding.disagreement_reason = None
        finding.state = "PENDING_OWNER"
    else:
        require(action == "RECORD_DISAGREEMENT" and finding.state == "DISPUTED")
        authors = {p.uploaded_by_user_id for p in state.photos.values()
                   if p.finding_id == finding.id and p.sealed_at}
        if authors != set(state.people.values()):
            raise NotReady()
        finding.disagreement_reason = body.reason
        finding.state = "DISAGREEMENT"
    payload = dict(position, task_id=str(task.id), finding_id=str(finding.id) if finding else None)
    state.record(action, payload, event_id)
    # Ссылка предложения должна указывать на уже записанное событие.
    state.db.flush([row for row in state.db.new if isinstance(row, CheckoutEvent)])
    return finding.id if finding else None
