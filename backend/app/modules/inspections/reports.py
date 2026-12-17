"""Итоговый снимок сохраняется один раз в транзакции завершения."""

import json

from sqlalchemy import select

from app.core.exceptions import InvalidStateError, NotFoundError, ServiceUnavailableError
from app.modules.acts.security import canonical_bytes, snapshot_digest
from app.modules.inspections import repository as repo
from app.modules.inspections.exceptions import NotReady
from app.modules.inspections.models import Inspection
from app.modules.maintenance.models import ItemObservation


def finalize(view, body):
    obj = view.obj
    pairs = []
    for task in view.tasks.values():
        pair = view.pair(task)
        pair.pop("allowed_actions")
        status = pair["comparison_status"]
        if (not pair["sealed_at"] or status == "PENDING"
                or (status == "CURRENT_ONLY") != (task.kind == "NO_BASELINE")
                or (status == "CHANGES_FOUND") != bool(pair["findings"])):
            raise NotReady()
        pairs.append(pair)
    targets = {p.id: view.tasks[p.task_id].inventory_item_id for p in view.current.values()}
    for item in body.observations:
        if any(targets.get(key) != item.item_id for key in item.photo_ids):
            raise NotFoundError()
    obj.status = "COMPLETED"
    obj.completed_at = view.now
    obj.completed_by_user_id = view.actor
    card = view.card().model_dump(exclude={"allowed_actions", "report_sha256", "events"})
    snapshot = dict(
        **card, schema_version=1, manual=True, jointly_signed=False,
        completed_by_user_id=view.actor, pairs=pairs,
        observations=[o.model_dump() for o in body.observations],
    )
    obj.report_snapshot = json.loads(canonical_bytes(snapshot))
    obj.report_sha256 = snapshot_digest(obj.report_snapshot)


def observe(db, view, event, body):
    for item in body.observations:
        db.add(ItemObservation(
            inventory_item_id=item.item_id, inspection_id=view.obj.id,
            inspection_event_id=event.id, reported_by_user_id=view.actor,
            kind="INSPECTION_RESULT", condition=item.condition, note=item.note,
            observed_at=view.now,
        ))


def report(obj):
    if obj.status != "COMPLETED":
        raise InvalidStateError()
    if snapshot_digest(obj.report_snapshot) != obj.report_sha256:
        raise ServiceUnavailableError()
    return dict(report_snapshot=obj.report_snapshot, report_sha256=obj.report_sha256)


def list_completed_inspection_reports(db, actor, contract):
    repo.access(db, actor, contract)
    return [report(obj) for obj in db.scalars(select(Inspection).where(
        Inspection.contract_id == contract, Inspection.status == "COMPLETED",
    ).order_by(Inspection.completed_at, Inspection.id).execution_options(populate_existing=True))]
