"""Согласованное чтение осмотра и проверки команд под блокировкой договора."""

from collections import defaultdict
from zoneinfo import ZoneInfo

from sqlalchemy import func, select

from app.core.exceptions import InvalidStateError, NotFoundError, PermissionDeniedError
from app.modules.contracts.models import Contract
from app.modules.contracts.permissions import ContractPermission as Permission
from app.modules.contracts.permissions import require_contract_permission
from app.modules.inspections import baseline, schemas
from app.modules.inspections.config import settings
from app.modules.inspections.exceptions import VersionConflict
from app.modules.inspections.models import (
    Inspection,
    InspectionEvent,
    InspectionFinding,
    InspectionPhoto,
    InspectionRoom,
    InspectionTask,
)
from app.modules.inventory.revisions import lock_inventory_for_action
from app.modules.inventory.schemas import MAX_REVISION
from app.modules.maintenance.models import ItemObservation

OWNER = Permission.MANAGE_INSPECTIONS
TENANT = Permission.CAPTURE_INSPECTIONS
READ = Permission.READ_INSPECTIONS


def access(db, actor, contract, permission=READ):
    if permission == READ:
        # Общий захват совместим с чтением и исключает смену версии между запросами.
        db.scalar(select(Contract.id).where(Contract.id == contract).with_for_update(read=True))
    return require_contract_permission(db, contract, actor, permission)


def get(db, actor, contract, iid, permission=READ, *, inventory=None):
    if permission != READ and inventory is None:
        inventory = lock_inventory_for_action(db, contract, actor, permission)
    member = access(db, actor, contract, permission)
    query = select(Inspection).where(Inspection.contract_id == contract, Inspection.id == iid)
    if inventory is not None:
        query = query.with_for_update()
    obj = db.scalar(query.execution_options(populate_existing=True))
    if obj is None:
        raise NotFoundError()
    expected = obj.assigned_to_user_id if member.role == "TENANT" else obj.requested_by_user_id
    if actor != expected:
        raise PermissionDeniedError()
    if inventory is not None:
        revision, _ = baseline.signed(db, inventory)
        baseline.require(inventory.id == obj.inventory_id and revision.id == obj.move_in_revision_id
                         and revision.sha256 == obj.move_in_sha256)
    return obj


def version(obj, expected):
    if obj.version != expected:
        raise VersionConflict(obj.version)
    if obj.version >= MAX_REVISION:
        raise InvalidStateError()


def photo_data(p):
    return schemas.Photo.model_validate(dict(
        **vars(p), content_path=f"/api/v1/inspection-media/{p.id}/content",
    ))


def progress(rows):
    total = len(rows)
    captured = sum(not t["capture_required"] for t in rows)
    assessed = sum(t["comparison_status"] != "PENDING" for t in rows)
    return dict(total_tasks=total, captured_tasks=captured, remaining_tasks=total - captured,
                assessed_tasks=assessed, remaining_assessments=total - assessed,
                findings_count=sum(len(t["findings"]) for t in rows))


class View:
    def __init__(self, db, obj, actor):
        self.obj = obj
        self.actor = actor
        self.tenant = actor == obj.assigned_to_user_id
        self.active = db.scalar(select(Contract.lifecycle_status).where(
            Contract.id == obj.contract_id,
        )) == "ACTIVE" and obj.version < MAX_REVISION
        self.now = db.scalar(select(func.clock_timestamp()))

        def rows(model, *order):
            return list(db.scalars(select(model).where(model.inspection_id == obj.id)
                                   .order_by(*order).execution_options(populate_existing=True)))

        self.rooms = {r.id: r for r in rows(InspectionRoom, InspectionRoom.sort_order)}
        self.tasks = {t.id: t for t in rows(InspectionTask, InspectionTask.sort_order)}
        self.photos = rows(InspectionPhoto, InspectionPhoto.received_at, InspectionPhoto.id)
        self.current = {p.task_id: p for p in self.photos if not p.superseded_at}
        self.previous = defaultdict(list)
        for p in self.photos:
            if p.superseded_at:
                self.previous[p.task_id].append(p)
        self.findings = defaultdict(list)
        for f in rows(InspectionFinding, InspectionFinding.sort_order):
            self.findings[f.photo_id].append(f)
        self.events = rows(InspectionEvent, InspectionEvent.inspection_version)
        self.repairs = defaultdict(list)
        for record in db.scalars(select(ItemObservation).where(
            ItemObservation.inventory_item_id.in_(
                [t.inventory_item_id for t in self.tasks.values() if t.inventory_item_id],
            ), ItemObservation.kind == "REPAIR_RESULT",
        ).order_by(ItemObservation.observed_at, ItemObservation.id)):
            self.repairs[record.inventory_item_id].append(
                schemas_context(record),
            )

    def task(self, task_id):
        if task_id not in self.tasks:
            raise NotFoundError()
        return self.tasks[task_id]

    def actions(self, task=None):
        state = self.obj.status
        if not self.active or state in ("CANCELLED", "COMPLETED"):
            return []
        if self.tenant:
            if state == "REQUESTED" and task is None:
                return ["START"]
            if state != "IN_PROGRESS":
                return []
            if task:
                photo = self.current.get(task.id)
                if not photo:
                    return ["UPLOAD"]
                return [] if photo.sealed_at else ["DELETE"]
            return ["SUBMIT"] if len(self.current) == len(self.tasks) else []
        result = [] if task else ["CANCEL"]
        if state == "SUBMITTED":
            if task:
                result.append("ASSESS")
                if len(self.previous[task.id]) + 1 < settings().max_sealed_photos_per_task:
                    result.append("RETAKE")
            else:
                if any("RETAKE" in self.actions(t) for t in self.tasks.values()):
                    result.append("RETAKE")
                if len(self.current) == len(self.tasks) and all(
                    p.comparison_status != "PENDING" and p.sealed_at for p in self.current.values()
                ):
                    result.append("COMPLETE")
        return result

    def assessment(self, p):
        return dict(
            comparison_status=p.comparison_status, note=p.assessment_note,
            assessed_at=p.assessed_at, assessed_by_user_id=p.assessed_by_user_id,
            findings=[dict(id=f.id, kind=f.kind, description=f.description,
                           maintenance_observation_id=f.maintenance_observation_id)
                      for f in self.findings[p.id]],
        )

    def pair(self, task, *, history=False):
        room = self.rooms[task.inspection_room_id]
        p = self.current.get(task.id)
        visible = p and (self.tenant or p.sealed_at)
        result = dict(
            task_id=task.id, inspection_room_id=room.id, room_id=room.inventory_room_id,
            item_id=task.inventory_item_id, kind=task.kind, sort_order=task.sort_order,
            target_snapshot=task.target_snapshot, angle_key=task.angle_key,
            baseline_photo=task.baseline_photo_snapshot,
            current_photo=photo_data(p).model_dump(mode="json") if visible else None,
            capture_required=p is None, allowed_actions=self.actions(task),
            comparison_status="PENDING", findings=[], repairs=self.repairs[task.inventory_item_id],
        )
        if visible:
            result.update(self.assessment(p), sealed_at=p.sealed_at)
        if history:
            result["history"] = [
                dict(photo=photo_data(old).model_dump(mode="json"),
                     sealed_at=old.sealed_at,
                     superseded_at=old.superseded_at, **self.assessment(old))
                for old in self.previous[task.id]
            ]
        return result

    def card(self):
        obj = self.obj
        zone = ZoneInfo(obj.deadline_timezone)
        pairs = [self.pair(t) for t in self.tasks.values()]
        rooms = [dict(**r.room_snapshot, inspection_room_id=r.id, progress=progress(
            [p for p in pairs if p["inspection_room_id"] == r.id],
        )) for r in self.rooms.values()]
        events = [dict(event_type=e.event_type, actor_id=e.actor_id, occurred_at=e.occurred_at,
                       inspection_version=e.inspection_version, payload=e.payload)
                  for e in self.events]
        reason = next((e.payload["reason"] for e in reversed(self.events)
                       if e.event_type == "RETAKE_REQUESTED"), None)
        return schemas.Card.model_validate(dict(
            **{c.name: getattr(obj, c.name) for c in Inspection.__table__.columns
               if c.name in schemas.Card.model_fields},
            inspection_id=obj.id, inspection_version=obj.version, rooms=rooms, events=events,
            progress=progress(pairs), last_retake_reason=reason, allowed_actions=self.actions(),
            is_overdue=obj.status in ("REQUESTED", "IN_PROGRESS")
            and self.now.astimezone(zone).date() > obj.due_on,
            submitted_late=(obj.submitted_at.astimezone(zone).date() > obj.due_on
                            if obj.submitted_at else None),
        ))


def schemas_context(record):
    return dict(id=record.id, maintenance_request_id=record.maintenance_request_id,
                condition=record.condition, note=record.note, observed_at=record.observed_at)
