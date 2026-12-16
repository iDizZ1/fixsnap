"""Загрузка одного кадра через журнал Media."""

from dataclasses import dataclass
from uuid import UUID

from sqlalchemy import func, select

from app.core.exceptions import InvalidStateError, NotFoundError, PermissionDeniedError
from app.modules.acts.security import snapshot_digest
from app.modules.contracts.permissions import require_contract_permission
from app.modules.inspections import baseline, schemas
from app.modules.inspections import repository as repo
from app.modules.inspections.config import settings
from app.modules.inspections.exceptions import Quota, TaskFilled
from app.modules.inspections.models import (
    Inspection,
    InspectionPhoto,
    InspectionRoom,
    InspectionTask,
)
from app.modules.inventory.revisions import lock_inventory_for_action
from app.modules.media.enums import TargetKind, UploadContext
from app.modules.media.repository import Target, get_attempt


def target_for(db, iid, task_id):
    row = db.execute(
        select(InspectionTask, InspectionRoom.inventory_room_id)
        .join(InspectionRoom, InspectionRoom.id == InspectionTask.inspection_room_id)
        .where(InspectionTask.inspection_id == iid, InspectionTask.id == task_id),
    ).one_or_none()
    if not row:
        raise NotFoundError()
    task, room = row
    if task.inventory_item_id:
        return task, TargetKind.ITEM, task.inventory_item_id
    return task, TargetKind.ROOM, room


def read_target(db, actor, contract, iid, task_id):
    try:
        obj = repo.get(db, actor, contract, iid)
        _, kind, key = target_for(db, iid, task_id)
        if actor != obj.assigned_to_user_id:
            raise PermissionDeniedError()
        return Target(contract, kind, key)
    finally:
        db.rollback()


@dataclass(frozen=True)
class InspectionUpload:
    actor_id: UUID
    target: Target
    inspection_id: UUID
    task_id: UUID
    fields: schemas.Capture

    @property
    def client_id(self):
        return self.fields.client_upload_id

    def matches_target(self, entry):
        return (entry.context == UploadContext.INSPECTION
                and entry.contract_id == self.target.contract_id
                and entry.inspection_id == self.inspection_id
                and entry.inspection_task_id == self.task_id
                and entry.target_kind == self.target.kind and entry.target_id == self.target.id)

    def read_attempt(self, db):
        obj = repo.get(db, self.actor_id, self.target.contract_id, self.inspection_id)
        _, kind, key = target_for(db, obj.id, self.task_id)
        if self.target.kind != kind or self.target.id != key:
            raise NotFoundError()
        if self.actor_id != obj.assigned_to_user_id:
            raise PermissionDeniedError()
        entry = get_attempt(db, self.actor_id, self.client_id)
        photo = None
        if entry and self.matches_target(entry):
            photo = db.scalar(select(InspectionPhoto).where(
                InspectionPhoto.id == entry.media_id, InspectionPhoto.task_id == self.task_id,
                InspectionPhoto.storage_key == entry.storage_key,
            ).execution_options(populate_existing=True))
        return entry, photo

    def require_new(self, db):
        require_contract_permission(db, self.target.contract_id, self.actor_id, repo.TENANT)

    def lock_inventory(self, db):
        return lock_inventory_for_action(db, self.target.contract_id, self.actor_id, repo.TENANT)

    def lock_target(self, db, inventory):
        obj = repo.get(db, self.actor_id, self.target.contract_id, self.inspection_id,
                       repo.TENANT, inventory=inventory)
        task, kind, key = target_for(db, obj.id, self.task_id)
        if self.target.kind != kind or self.target.id != key:
            raise NotFoundError()
        if obj.status != "IN_PROGRESS":
            raise InvalidStateError()
        return obj, task

    def check_version(self, inventory, locked):
        repo.version(locked[0], self.fields.expected_version)

    def check_quota(self, db, inventory_id, size, media_settings):
        p = InspectionPhoto
        total, own, count, current = db.execute(
            select(
                func.coalesce(func.sum(p.size_bytes), 0),
                func.coalesce(
                    func.sum(p.size_bytes).filter(p.inspection_id == self.inspection_id), 0,
                ),
                func.count().filter(p.task_id == self.task_id),
                func.count().filter(p.task_id == self.task_id, p.superseded_at.is_(None)),
            ).select_from(p).join(Inspection, Inspection.id == p.inspection_id)
            .where(Inspection.contract_id == self.target.contract_id),
        ).one()
        if current:
            raise TaskFilled()
        limits = settings()
        if (total + size > limits.contract_max_bytes or own + size > limits.max_bytes
                or count >= limits.max_sealed_photos_per_task):
            raise Quota()

    def fingerprint(self, digest):
        data = self.fields.model_dump(exclude={"client_upload_id"})
        data.update(contract_id=self.target.contract_id, inspection_id=self.inspection_id,
                    task_id=self.task_id, kind=self.target.kind, target_id=self.target.id,
                    context="INSPECTION", sha256=digest)
        return snapshot_digest(data)

    def reservation_fields(self):
        return dict(context=UploadContext.INSPECTION, inspection_id=self.inspection_id,
                    inspection_task_id=self.task_id)

    def attach(self, db, inventory, locked, entry, data):
        photo = InspectionPhoto(
            inspection_id=self.inspection_id, task_id=self.task_id, upload_context="INSPECTION",
            angle_key=locked[1].angle_key, comparison_status="PENDING", **data,
        )
        db.add(photo)
        return photo

    def advance_version(self, db, inventory, locked, photo):
        obj, _ = locked
        obj.version += 1
        return obj.version

    def result(self, entry, photo):
        baseline.require(photo)
        return schemas.UploadResult(
            inspection_id=self.inspection_id, task_id=self.task_id, photo=repo.photo_data(photo),
            inspection_version=entry.result_revision,
        )
