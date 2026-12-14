"""Адаптер загрузки фотографий к общему журналу Media."""

from dataclasses import dataclass
from hashlib import sha256
from json import dumps
from uuid import UUID

from pydantic import field_validator
from sqlalchemy import and_
from sqlalchemy.orm import Session

from app.core.exceptions import InvalidStateError, NotFoundError, ServiceUnavailableError
from app.modules.contracts.models import Contract
from app.modules.contracts.permissions import ContractPermission as Permission
from app.modules.inventory.models import Inventory
from app.modules.inventory.revisions import lock_inventory_for_action
from app.modules.inventory.schemas import Revision
from app.modules.maintenance import repository as repo
from app.modules.maintenance import service
from app.modules.maintenance.config import get_maintenance_settings
from app.modules.maintenance.enums import EventType, MaintenanceStatus, Phase
from app.modules.maintenance.models import MaintenancePhoto, MaintenanceRequest
from app.modules.maintenance.schemas import Photo, UploadResult
from app.modules.media.config import MediaSettings
from app.modules.media.enums import TargetKind, UploadContext
from app.modules.media.exceptions import MediaQuotaError
from app.modules.media.models import MediaUpload
from app.modules.media.repository import Target
from app.modules.media.schemas import CommonUploadFields


class PhotoFields(CommonUploadFields):
    expected_version: Revision
    phase: Phase

    @field_validator("expected_version", mode="before")
    @classmethod
    def parse_version(cls, value):
        if isinstance(value, str) and value.isascii() and value.isdigit() and len(value) <= 19:
            return int(value)
        return value


@dataclass(frozen=True, slots=True)
class MaintenanceUpload:
    actor_id: UUID
    target: Target
    request_id: UUID
    revision_id: UUID
    fields: PhotoFields

    @property
    def client_id(self):
        return self.fields.client_upload_id

    @property
    def context(self):
        if self.fields.phase == Phase.BEFORE:
            return UploadContext.MAINT_BEFORE
        return UploadContext.MAINT_AFTER

    @property
    def permission(self):
        if self.fields.phase == Phase.BEFORE:
            return Permission.MANAGE_MAINTENANCE_DRAFT
        return Permission.UPDATE_MAINTENANCE

    def matches_target(self, entry: MediaUpload) -> bool:
        return (
            entry.context == self.context and entry.contract_id == self.target.contract_id
            and entry.target_kind == TargetKind.ITEM and entry.target_id == self.target.id
            and entry.maintenance_request_id == self.request_id and entry.actor_id == self.actor_id
        )

    def read_attempt(self, db: Session):
        row = db.execute(
            repo.visible(self.actor_id).where(
                Contract.id == self.target.contract_id, MaintenanceRequest.id == self.request_id,
                MaintenanceRequest.inventory_item_id == self.target.id,
                MaintenanceRequest.move_in_revision_id == self.revision_id,
            ).outerjoin(MediaUpload, and_(
                MediaUpload.actor_id == self.actor_id,
                MediaUpload.client_upload_id == self.client_id,
            )).outerjoin(MaintenancePhoto, and_(
                MaintenancePhoto.request_id == self.request_id,
                MaintenancePhoto.id == MediaUpload.media_id,
                MaintenancePhoto.storage_key == MediaUpload.storage_key,
            )).add_columns(MediaUpload, MaintenancePhoto),
        ).one_or_none()
        if row is None:
            raise NotFoundError()
        return row[1], row[2]

    def _target(self, db: Session, *, lock: bool) -> MaintenanceRequest:
        ctx = repo.access(db, self.actor_id, self.target.contract_id, self.permission)
        ticket = repo.get_ticket(db, self.actor_id, ctx.contract_id, self.request_id, lock=lock)
        if (ticket.inventory_item_id != self.target.id or self.target.kind != TargetKind.ITEM
                or ticket.move_in_revision_id != self.revision_id):
            raise NotFoundError()
        if self.fields.phase == Phase.BEFORE:
            if ticket.created_by_user_id != self.actor_id:
                raise NotFoundError()
            if ticket.status != MaintenanceStatus.DRAFT:
                raise InvalidStateError()
        elif ticket.status != MaintenanceStatus.IN_PROGRESS:
            raise InvalidStateError()
        if lock:
            repo.item_context(db, ctx, ticket.inventory_item_id, self.revision_id)
        return ticket

    def require_new(self, db: Session) -> None:
        repo.check_version(self._target(db, lock=False), self.fields.expected_version)

    def lock_inventory(self, db: Session) -> Inventory:
        return lock_inventory_for_action(
            db, self.target.contract_id, self.actor_id, self.permission,
        )

    def lock_target(self, db: Session, inventory: Inventory) -> MaintenanceRequest:
        return self._target(db, lock=True)

    def check_version(self, inventory: Inventory, locked: MaintenanceRequest) -> None:
        repo.check_version(locked, self.fields.expected_version)

    def check_quota(self, db: Session, inventory_id: UUID, size: int,
                    settings: MediaSettings) -> None:
        limits = get_maintenance_settings()
        count, used = repo.photo_usage(db, inventory_id, self.request_id, self.fields.phase)
        limit = (limits.before_max_photos if self.fields.phase == Phase.BEFORE
                 else limits.after_max_photos)
        if count >= limit or used + size > limits.contract_max_bytes:
            raise MediaQuotaError()

    def fingerprint(self, digest: str) -> str:
        data = self.fields.model_dump(mode="json", exclude={"client_upload_id"})
        data.update(
            contract_id=str(self.target.contract_id), item_id=str(self.target.id),
            request_id=str(self.request_id), move_in_revision_id=str(self.revision_id),
            context=self.context, sha256=digest,
        )
        return sha256(dumps(data, sort_keys=True, separators=(",", ":")).encode()).hexdigest()

    def reservation_fields(self):
        return {"context": self.context, "maintenance_request_id": self.request_id}

    def attach(self, db, inventory, locked, entry, data):
        photo = MaintenancePhoto(
            request_id=locked.id, phase=self.fields.phase, context=self.context, **data,
        )
        db.add(photo)
        return photo

    def advance_version(self, db, inventory, locked, photo):
        service.record(
            db, locked, self.actor_id, EventType.PHOTO_ADDED, locked.status,
            photo.received_at, {"photo_id": str(photo.id), "phase": photo.phase},
        )
        return locked.version

    def result(self, entry, photo):
        if photo is None:
            raise ServiceUnavailableError()
        return UploadResult(
            request_id=self.request_id, request_version=entry.result_revision,
            photo=Photo.model_validate(photo),
        )


def read_target(db: Session, actor: UUID, contract: UUID, request_id: UUID):
    try:
        ticket = repo.get_ticket(db, actor, contract, request_id)
        target = Target(contract, TargetKind.ITEM, ticket.inventory_item_id)
        return target, ticket.move_in_revision_id
    finally:
        db.rollback()
