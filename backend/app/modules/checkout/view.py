"""Проекции текущих пар и расчёта для одной версии выезда."""

from collections import defaultdict

from sqlalchemy import select

from app.modules.acts.security import snapshot_digest
from app.modules.checkout.decisions import TERMINAL
from app.modules.checkout.settlement import calculate_deposit_refund
from app.modules.checkout.uploads import photo_data
from app.modules.inspections.baseline import require as integrity
from app.modules.inspections.reports import list_completed_inspection_reports
from app.modules.maintenance.models import ItemObservation, MaintenanceRequest
from app.modules.media.models import MediaUpload


def fields(row):
    return {column.name: getattr(row, column.name) for column in row.__table__.columns}


def verify_photos(state):
    """Проверяем ссылки одним запросом перед отправкой и подписями."""
    entries = {row.media_id: row for row in state.db.scalars(select(MediaUpload).where(
        MediaUpload.checkout_id == state.obj.id, MediaUpload.state == "READY",
    ).execution_options(populate_existing=True))}
    for photo in state.photos.values():
        entry = entries.get(photo.id)
        integrity(entry and entry.expected_sha256 == photo.sha256
                  and entry.reserved_size_bytes == photo.size_bytes
                  and entry.storage_key == photo.storage_key
                  and entry.checkout_finding_id == photo.finding_id
                  and entry.checkout_task_id == photo.task_id
                  and entry.contract_id == state.cid
                  and entry.capture_generation == photo.capture_generation
                  and entry.actor_id == photo.uploaded_by_user_id)


def summary(state):
    obj = state.obj
    tasks = state.tasks.values()
    findings = [f for f in state.findings.values() if f.state != "SUPERSEDED"]
    sealed = sum(bool(p.sealed_at) for p in state.current.values())
    reviewed = sum(bool(t.owner_review and t.tenant_review) for t in tasks)
    blockers = []
    if not obj or obj.status != "IN_REVIEW":
        blockers.append("NOT_IN_REVIEW")
    if not tasks or sealed != len(tasks):
        blockers.append("MISSING_PHOTOS")
    if reviewed != len(tasks):
        blockers.append("MISSING_REVIEWS")
    evidence = defaultdict(set)
    for photo in state.photos.values():
        if photo.finding_id and photo.sealed_at:
            evidence[photo.finding_id].add(photo.uploaded_by_user_id)
    if any(f.state == "DISAGREEMENT" and evidence[f.id] != set(state.people.values())
           for f in findings):
        blockers.append("MISSING_EVIDENCE")
    if any(f.state not in TERMINAL for f in findings):
        blockers.append("OPEN_FINDINGS")
    disputed = any(f.state == "DISAGREEMENT" for f in findings) or any(
        t.owner_review and t.tenant_review
        and t.owner_review["result"] != t.tenant_review["result"] for t in tasks
    )
    return dict(
        ready_for_signature=not blockers, blocking_reasons=blockers,
        has_disagreements=disputed, checkout_version=obj.version if obj else 0,
        progress=dict(total_tasks=len(tasks), captured_tasks=len(state.current),
                      reviewed_tasks=reviewed, sealed_tasks=sealed, findings=len(findings)),
    )


def settlement(state):
    return calculate_deposit_refund(state.terms["deposit_minor"], state.findings.values())


def deposit(state):
    final = bool(state.rev and state.rev.state == "SIGNED")
    if final:
        integrity(snapshot_digest(state.rev.snapshot) == state.rev.sha256)
    amounts = state.rev.snapshot["settlement"] if final else settlement(state)
    return dict(**amounts, is_final=final, **summary(state))


def card(state):
    info = summary(state)
    actions = []
    can_start = state.lifecycle == "ACTIVE" and state.today >= state.dates()["available_from"]
    if can_start:
        actions.append("START_CHECKOUT")
    if state.lifecycle == "ACTIVE" and state.role == "OWNER":
        actions.append("RESCHEDULE_CHECKOUT")
    if state.lifecycle == "CHECKOUT" and not state.frozen:
        if state.obj.status == "CAPTURING":
            if len(state.tasks) == len(state.current):
                actions.append("SUBMIT")
        else:
            actions.append("RETAKE")
            if info["ready_for_signature"] and state.role == "OWNER":
                actions.append("PREPARE_MOVE_OUT")
    common = dict(**info, my_role=state.role, allowed_actions=actions,
                  move_out_revision_id=state.rev.id if state.rev else None,
                  move_out_state=state.rev.state if state.rev else None, frozen=state.frozen)
    return dict(
        **common, **state.dates(), contract_id=state.cid, lifecycle_status=state.lifecycle,
        can_start=can_start, checkout=dict(**fields(state.obj), **common) if state.obj else None,
    )


def context(state):
    history = defaultdict(list)
    items = {t.item_id for t in state.tasks.values() if t.item_id}
    for row in state.db.scalars(select(ItemObservation).where(
        ItemObservation.inventory_item_id.in_(items),
        ItemObservation.move_out_revision_id.is_(None),
    ).order_by(ItemObservation.observed_at, ItemObservation.id)):
        history[row.inventory_item_id].append(fields(row))
    for row in state.db.scalars(select(MaintenanceRequest).where(
        MaintenanceRequest.inventory_item_id.in_(items),
        MaintenanceRequest.submitted_at.is_not(None),
    ).order_by(MaintenanceRequest.id)):
        history[row.inventory_item_id].append(dict(
            kind="MAINTENANCE", id=row.id, status=row.status, description=row.description,
        ))
    return history


def pairs(state, tasks, *, snapshot=False):
    history = context(state)
    reports = list_completed_inspection_reports(state.db, state.actor, state.cid)
    previous = defaultdict(list)
    for report in reports:
        for pair in report["report_snapshot"]["pairs"]:
            previous[(pair["room_id"], pair["item_id"])].append(dict(
                report_sha256=report["report_sha256"], pair=pair,
            ))
    evidence, changes, old = defaultdict(list), defaultdict(list), defaultdict(list)
    for p in state.photos.values():
        if p.finding_id:
            evidence[p.finding_id].append(photo_data(p))
        elif p.superseded_at:
            old[p.task_id].append(p)
    for f in state.findings.values():
        changes[f.photo_id].append(dict(**fields(f), evidence=evidence[f.id]))
    result = []
    for t in tasks:
        p = state.current.get(t.id)
        visible = p and (p.sealed_at or p.uploaded_by_user_id == state.actor)
        row = dict(
            **fields(t), has_photo=bool(p), photo=photo_data(p) if visible else None,
            findings=changes[p.id] if p else [], history=history[t.item_id],
            inspections=previous[(str(t.room_id), str(t.item_id) if t.item_id else None)],
        )
        if not snapshot:
            actions = []
            if not state.frozen and state.lifecycle == "CHECKOUT":
                if state.obj.status == "CAPTURING":
                    if not p:
                        actions.append("UPLOAD")
                    elif visible and not p.sealed_at:
                        actions.append("DELETE")
                else:
                    actions.extend(["RETAKE", "FINDING", "REVIEWED"])
            row.update(allowed_actions=actions, generations=[
                dict(photo=photo_data(o), findings=changes[o.id]) for o in old[t.id]
            ])
        result.append(row)
    return result
