"""Запросы Media API в текущей транзакции."""

from dataclasses import dataclass
from uuid import UUID

from sqlalchemy import and_, func, or_, select, true
from sqlalchemy.orm import Session, aliased

from app.core.exceptions import NotFoundError, PermissionDeniedError, ServiceUnavailableError
from app.modules.contracts.models import Contract, ContractParticipant
from app.modules.contracts.permissions import ContractPermission, get_allowed_actions_for_state
from app.modules.inventory import repository as inventory_repository
from app.modules.inventory.models import Inventory, InventoryItem, InventoryRoom
from app.modules.inventory.schemas import MAX_REVISION
from app.modules.media.enums import TargetKind, UploadState
from app.modules.media.exceptions import TargetHasPhotosError
from app.modules.media.models import MediaFile, MediaUpload
from app.modules.media.schemas import PhotoDetails, PhotoList
from app.modules.users.models import User


@dataclass(frozen=True, slots=True)
class Target:
    contract_id: UUID
    kind: TargetKind
    id: UUID

    @property
    def model(self):
        return InventoryRoom if self.kind == TargetKind.ROOM else InventoryItem

    @property
    def photo_column(self):
        return (
            MediaFile.inventory_room_id
            if self.kind == TargetKind.ROOM else MediaFile.inventory_item_id
        )

    def lock(self, db: Session, inventory_id: UUID) -> None:
        getter = (
            inventory_repository.get_room_for_inventory
            if self.kind == TargetKind.ROOM else inventory_repository.get_item_for_inventory
        )
        getter(db, inventory_id, self.id, lock=True)


def _access(actor_id: UUID):
    return (
        select(Inventory.revision, Inventory.status, Contract.lifecycle_status,
               ContractParticipant.role)
        .select_from(Inventory)
        .join(Contract, Contract.id == Inventory.contract_id)
        .join(ContractParticipant, and_(
            ContractParticipant.contract_id == Contract.id,
            ContractParticipant.user_id == actor_id,
        ))
        .join(User, User.id == ContractParticipant.user_id)
        .where(User.deactivated_at.is_(None))
        .execution_options(populate_existing=True)
    )


def _target_access(actor_id: UUID, target: Target):
    model = target.model
    return (
        _access(actor_id)
        .join(model, model.inventory_id == Inventory.id)
        .where(Inventory.contract_id == target.contract_id, model.id == target.id)
    )


def _check_access(row) -> None:
    if row is None:
        raise NotFoundError()
    _, inventory_status, contract_status, role = row[:4]
    if ContractPermission.READ_INVENTORY not in get_allowed_actions_for_state(
        role, contract_status, inventory_status,
    ):
        raise PermissionDeniedError("Опись недоступна для просмотра")


def require_target_read(db: Session, actor_id: UUID, target: Target) -> None:
    _check_access(db.execute(_target_access(actor_id, target)).one_or_none())


def list_photos(
    db: Session, actor_id: UUID, target: Target, limit: int, offset: int,
) -> PhotoList:
    photo_filter = target.photo_column == target.id
    total = select(func.count()).select_from(MediaFile).where(photo_filter).scalar_subquery()
    page = (
        select(MediaFile).where(photo_filter)
        .order_by(MediaFile.received_at, MediaFile.id)
        .offset(min(offset, MAX_REVISION)).limit(limit).subquery()
    )
    photo = aliased(MediaFile, page)
    rows = db.execute(
        _target_access(actor_id, target).add_columns(total, photo)
        .outerjoin(photo, true())
        .order_by(photo.received_at, photo.id),
    ).all()
    _check_access(rows[0] if rows else None)
    return PhotoList(
        items=[PhotoDetails.model_validate(row[5]) for row in rows if row[5] is not None],
        total=rows[0][4], inventory_revision=rows[0][0], limit=limit, offset=offset,
    )


def _in_inventory(inventory_id):
    return or_(
        MediaFile.inventory_room_id.in_(
            select(InventoryRoom.id).where(InventoryRoom.inventory_id == inventory_id)
            .correlate(Inventory),
        ),
        MediaFile.inventory_item_id.in_(
            select(InventoryItem.id).where(InventoryItem.inventory_id == inventory_id)
            .correlate(Inventory),
        ),
    )


def get_photo(db: Session, actor_id: UUID, media_id: UUID) -> tuple[Target, MediaFile]:
    row = db.execute(
        _access(actor_id)
        .add_columns(Inventory.contract_id, MediaFile)
        .join(MediaFile, _in_inventory(Inventory.id))
        .where(MediaFile.id == media_id),
    ).one_or_none()
    _check_access(row)
    photo = row[5]
    if photo.inventory_room_id is not None:
        return Target(row[4], TargetKind.ROOM, photo.inventory_room_id), photo
    return Target(row[4], TargetKind.ITEM, photo.inventory_item_id), photo


def get_attempt(
    db: Session, actor_id: UUID, client_id: UUID, *, lock: bool = False,
) -> MediaUpload | None:
    query = (
        select(MediaUpload)
        .where(MediaUpload.actor_id == actor_id, MediaUpload.client_upload_id == client_id)
        .execution_options(populate_existing=True)
    )
    if lock:
        query = query.with_for_update(of=MediaUpload)
    return db.scalar(query)


def read_attempt(
    db: Session, actor_id: UUID, target: Target, client_id: UUID,
) -> tuple[MediaUpload | None, MediaFile | None]:
    # Проверка доступа, результат и действующее фото имеют один SQL-снимок.
    row = db.execute(
        _target_access(actor_id, target)
        .add_columns(MediaUpload, MediaFile)
        .outerjoin(MediaUpload, and_(
            MediaUpload.actor_id == actor_id, MediaUpload.client_upload_id == client_id,
        ))
        .outerjoin(MediaFile, and_(
            MediaFile.id == MediaUpload.media_id, MediaFile.storage_key == MediaUpload.storage_key,
            target.photo_column == target.id,
        )),
    ).one_or_none()
    _check_access(row)
    return row[4], row[5]


def get_journal_for_photo(db: Session, photo: MediaFile) -> MediaUpload:
    entry = db.scalar(
        select(MediaUpload).where(
            MediaUpload.media_id == photo.id,
            MediaUpload.storage_key == photo.storage_key,
            MediaUpload.state == UploadState.READY,
        ).with_for_update(of=MediaUpload).execution_options(populate_existing=True),
    )
    if entry is None:
        raise ServiceUnavailableError()
    return entry


def quota_usage(db: Session, target: Target, inventory_id: UUID) -> tuple[int, int]:
    return tuple(db.execute(
        select(
            func.count().filter(target.photo_column == target.id),
            func.coalesce(func.sum(MediaFile.size_bytes), 0),
        ).where(_in_inventory(inventory_id)),
    ).one())


def unsettled_bytes(db: Session, contract_id: UUID) -> int:
    return db.scalar(select(func.coalesce(func.sum(MediaUpload.reserved_size_bytes), 0)).where(
        MediaUpload.contract_id == contract_id,
        MediaUpload.state.in_((UploadState.PENDING, UploadState.CLEANUP_PENDING)),
    ))


def pending_for_actor(db: Session, actor_id: UUID) -> int:
    return db.scalar(select(func.count()).select_from(MediaUpload).where(
        MediaUpload.actor_id == actor_id, MediaUpload.state == UploadState.PENDING,
    ))


def require_no_photos(db: Session, *, room_id: UUID | None = None,
                      item_id: UUID | None = None) -> None:
    if room_id is not None:
        has_photo = or_(
            MediaFile.inventory_room_id == room_id,
            MediaFile.inventory_item_id.in_(
                select(InventoryItem.id).where(InventoryItem.room_id == room_id),
            ),
        )
    else:
        has_photo = MediaFile.inventory_item_id == item_id
    if db.scalar(select(select(MediaFile.id).where(has_photo).exists())):
        raise TargetHasPhotosError()
