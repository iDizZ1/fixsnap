"""Права, ревизии и короткие транзакции между операциями хранилища."""

import logging
from collections.abc import Callable
from dataclasses import dataclass
from datetime import timedelta
from typing import BinaryIO, Protocol, runtime_checkable
from uuid import UUID, uuid4

from sqlalchemy import func, select, text
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.exceptions import (
    AppError,
    BusinessValidationError,
    NotFoundError,
    ServiceUnavailableError,
)
from app.integrations.storage.base import StorageProvider, StoredObject
from app.integrations.storage.config import StorageSettings
from app.integrations.storage.exceptions import (
    EmptyFileError,
    FileTooLargeError,
    InvalidImageError,
    InvalidStorageKeyError,
    StorageAccessError,
    StorageError,
    StorageObjectAlreadyExistsError,
    StorageWriteOutcomeUnknownError,
)
from app.integrations.storage.images import ImageInfo, prepare_image
from app.modules.contracts.permissions import require_inventory_editable
from app.modules.inventory import revisions
from app.modules.inventory.models import Inventory
from app.modules.media import repository
from app.modules.media.config import KEY_PREFIX, MediaSettings
from app.modules.media.enums import TargetKind, UploadContext, UploadState, WriteOutcome
from app.modules.media.exceptions import (
    MediaFileTooLargeError,
    MediaQuotaError,
    UploadConflictError,
    UploadInProgressError,
)
from app.modules.media.models import MediaFile, MediaUpload
from app.modules.media.repository import Target
from app.modules.media.schemas import (
    CommonUploadFields,
    DeleteResult,
    PhotoDetails,
    UploadFields,
    UploadResult,
)

logger = logging.getLogger(__name__)


@runtime_checkable
class TargetVersion[Locked, Photo](Protocol):
    """Операции со своей версией цели вместо ревизии исходной описи."""

    def check_version(self, inventory: Inventory, locked: Locked) -> None: ...
    def advance_version(
        self, db: Session, inventory: Inventory, locked: Locked, photo: Photo,
    ) -> int: ...


class UploadOperation[Photo, Locked, Result](Protocol):
    actor_id: UUID
    target: Target
    fields: CommonUploadFields

    @property
    def client_id(self) -> UUID: ...
    def matches_target(self, entry: MediaUpload) -> bool: ...
    def read_attempt(self, db: Session) -> tuple[MediaUpload | None, Photo | None]: ...
    def require_new(self, db: Session) -> None: ...
    def lock_inventory(self, db: Session) -> Inventory: ...
    def lock_target(self, db: Session, inventory: Inventory) -> Locked: ...
    def check_quota(
        self, db: Session, inventory_id: UUID, size: int, settings: MediaSettings,
    ) -> None: ...
    def fingerprint(self, digest: str) -> str: ...
    def reservation_fields(self) -> dict: ...
    def attach(
        self, db: Session, inventory: Inventory, locked: Locked,
        entry: MediaUpload, data: dict,
    ) -> Photo: ...
    def result(self, entry: MediaUpload, photo: Photo | None) -> Result: ...


@dataclass(frozen=True, slots=True)
class UploadRequest:
    actor_id: UUID
    target: Target
    fields: UploadFields

    @property
    def client_id(self) -> UUID:
        return self.fields.client_upload_id

    def matches_target(self, entry: MediaUpload) -> bool:
        return (entry.context, entry.contract_id, entry.target_kind, entry.target_id) == (
            UploadContext.ORIGINAL, self.target.contract_id, self.target.kind, self.target.id,
        )

    def read_attempt(self, db: Session) -> tuple[MediaUpload | None, MediaFile | None]:
        return repository.read_attempt(db, self.actor_id, self.target, self.client_id)

    def require_new(self, db: Session) -> None:
        require_inventory_editable(db, self.target.contract_id, self.actor_id)

    def lock_inventory(self, db: Session) -> Inventory:
        return revisions.lock_editable_inventory(db, self.target.contract_id, self.actor_id)

    def lock_target(self, db: Session, inventory: Inventory) -> None:
        self.target.lock(db, inventory.id)

    def check_quota(
        self, db: Session, inventory_id: UUID, size: int, settings: MediaSettings,
    ) -> None:
        count, used = repository.quota_usage(db, self.target, inventory_id)
        max_count = (
            settings.room_max_photos if self.target.kind == TargetKind.ROOM
            else settings.item_max_photos
        )
        if count >= max_count or used + size > settings.contract_max_bytes:
            raise MediaQuotaError()

    def fingerprint(self, digest: str) -> str:
        return self.fields.fingerprint(
            self.target.contract_id, self.target.kind, self.target.id, digest,
        )

    def reservation_fields(self) -> dict:
        return {}

    def attach(
        self, db: Session, inventory: Inventory, locked: None, entry: MediaUpload, data: dict,
    ) -> MediaFile:
        photo = MediaFile(
            inventory_room_id=self.target.id if self.target.kind == TargetKind.ROOM else None,
            inventory_item_id=self.target.id if self.target.kind == TargetKind.ITEM else None,
            **data,
        )
        db.add(photo)
        return photo

    def result(self, entry: MediaUpload, photo: MediaFile | None) -> UploadResult:
        if photo is None:
            raise NotFoundError()
        return UploadResult(
            photo=PhotoDetails.model_validate(photo), inventory_revision=entry.result_revision,
        )


@dataclass(frozen=True, slots=True)
class Reservation:
    id: UUID
    token: UUID
    key: str


def check_target_read(db: Session, actor_id: UUID, target: Target) -> None:
    try:
        repository.require_target_read(db, actor_id, target)
    finally:
        db.rollback()


def _check_attempt(request: UploadOperation, entry: MediaUpload) -> None:
    if not request.matches_target(entry) or entry.state in {
        UploadState.DELETED, UploadState.CLEANUP_PENDING,
    }:
        raise UploadConflictError()


def _attempt_after_rejected_command(db: Session, request: UploadOperation) -> bool:
    """После отказа новой команды проверяет журнал с актуальными правами чтения."""
    db.rollback()
    try:
        entry, _ = request.read_attempt(db)
        if entry is None:
            return False
        _check_attempt(request, entry)
        return True
    finally:
        db.rollback()


def _preflight(db: Session, request: UploadOperation) -> None:
    from app.core.exceptions import AppError

    try:
        entry, _ = request.read_attempt(db)
        if entry is None:
            try:
                request.require_new(db)
            except AppError as error:
                # Конкурентный запрос мог завершиться после первого чтения журнала.
                if error.status_code not in (403, 404, 409):
                    raise
                if not _attempt_after_rejected_command(db, request):
                    raise
        else:
            _check_attempt(request, entry)
    finally:
        db.rollback()


def _replay[Photo, Locked, Result](
    db: Session, request: UploadOperation[Photo, Locked, Result], request_hash: str,
) -> Result | None:
    try:
        entry, photo = request.read_attempt(db)
        if entry is None:
            return None
        _check_attempt(request, entry)
        if entry.request_hash != request_hash:
            raise UploadConflictError()
        if entry.state == UploadState.PENDING:
            raise UploadInProgressError()
        return request.result(entry, photo)
    finally:
        db.rollback()


def _commit_reservation(db: Session, reservation: Reservation) -> None:
    try:
        db.commit()
    except SQLAlchemyError:
        db.rollback()
        # Подтверждение через отдельную сессию после неопределённого commit.
        with Session(bind=db.get_bind()) as recovery:
            confirmed = recovery.scalar(select(MediaUpload.id).where(
                MediaUpload.id == reservation.id, MediaUpload.attempt_token == reservation.token,
                MediaUpload.storage_key == reservation.key,
                MediaUpload.state == UploadState.PENDING,
                MediaUpload.lease_until > func.clock_timestamp(),
            ))
        if confirmed is None:
            raise ServiceUnavailableError() from None


def _check_original_revision(request: UploadOperation, inventory: Inventory) -> None:
    if not isinstance(request.fields, UploadFields):
        raise ServiceUnavailableError("Не настроена проверка версии загрузки")
    revisions.check_inventory_revision(inventory, request.fields.expected_revision)


def _reserve(
    db: Session, request: UploadOperation, request_hash: str, info: ImageInfo,
    settings: MediaSettings,
) -> Reservation | None:
    from app.core.exceptions import AppError

    target = request.target
    try:
        try:
            inventory = request.lock_inventory(db)
        except AppError as error:
            # Повтор READY не требует права новой мутации (например, после LOCKED).
            if error.status_code not in (403, 404, 409):
                raise
            if not _attempt_after_rejected_command(db, request):
                raise
            return None
        # Выделенное пространство ключей, порядок после Contract → Inventory → User.
        db.execute(text("SELECT pg_advisory_xact_lock(146633557, hashtext(:actor))"),
                   {"actor": str(request.actor_id)})
        # Сначала журнал: проверки ревизии и статуса цели относятся к новой записи.
        if repository.get_attempt(db, request.actor_id, request.client_id, lock=True):
            db.rollback()
            return None
        locked = request.lock_target(db, inventory)
        if isinstance(request, TargetVersion):
            request.check_version(inventory, locked)
        else:
            _check_original_revision(request, inventory)
        request.check_quota(db, inventory.id, info.size_bytes, settings)
        if (
            repository.pending_for_actor(db, request.actor_id) >= settings.user_max_pending
            or repository.unsettled_bytes(db, target.contract_id) + info.size_bytes
            > settings.contract_max_unsettled_bytes
        ):
            raise MediaQuotaError()
        reservation = Reservation(uuid4(), uuid4(), f"{KEY_PREFIX}{uuid4().hex}.{info.extension}")
        entry = MediaUpload(
            id=reservation.id, actor_id=request.actor_id, client_upload_id=request.client_id,
            target_kind=target.kind, target_id=target.id, contract_id=target.contract_id,
            request_hash=request_hash, storage_key=reservation.key, media_id=uuid4(),
            state=UploadState.PENDING, reserved_size_bytes=info.size_bytes,
            **request.reservation_fields(),
            expected_sha256=info.sha256, write_outcome=WriteOutcome.UNCONFIRMED,
            attempt_token=reservation.token, lease_until=(
                db.scalar(select(func.clock_timestamp()))
                + timedelta(seconds=settings.upload_lease_seconds)
            ),
        )
        db.add(entry)
        db.flush()
        _commit_reservation(db, reservation)
        return reservation
    except IntegrityError as error:
        db.rollback()
        if getattr(getattr(error.orig, "diag", None), "constraint_name", None) == (
            "uq_media_uploads_actor_id_client_upload_id"
        ):
            return None
        raise ServiceUnavailableError() from None
    except Exception:
        db.rollback()
        raise


def queue_cleanup(
    db: Session, entry: MediaUpload, outcome: WriteOutcome, *, blocked: bool = False,
) -> None:
    # Планирование и захват задач используют одни часы PostgreSQL.
    due = None if blocked else db.scalar(select(func.clock_timestamp()))
    entry.state = UploadState.CLEANUP_PENDING
    entry.write_outcome = outcome
    entry.cleanup_blocked = blocked
    entry.cleanup_claim_id = None
    entry.lease_until = None
    entry.next_cleanup_at = due


def _record_failure(
    db: Session, reservation: Reservation, outcome: WriteOutcome, *, blocked: bool = False,
) -> None:
    try:
        with Session(bind=db.get_bind()) as recovery, recovery.begin():
            entry = recovery.scalar(
                select(MediaUpload).where(
                    MediaUpload.id == reservation.id,
                    MediaUpload.attempt_token == reservation.token,
                ).with_for_update(of=MediaUpload),
            )
            if entry is not None and entry.state in {
                UploadState.PENDING, UploadState.CLEANUP_PENDING,
            }:
                # READY после неопределённого commit нельзя переводить в очистку.
                queue_cleanup(recovery, entry, outcome, blocked=blocked or entry.cleanup_blocked)
    except SQLAlchemyError:
        logger.warning("Не удалось отметить попытку %s для очистки", reservation.id)


def _write(
    db: Session, storage: StorageProvider, reservation: Reservation, info: ImageInfo,
    prepared: BinaryIO, max_bytes: int,
) -> None:
    try:
        stored = storage.put(
            reservation.key, prepared, content_type=info.content_type, max_bytes=max_bytes,
        )
    except StorageWriteOutcomeUnknownError:
        _record_failure(db, reservation, WriteOutcome.UNKNOWN)
        raise ServiceUnavailableError() from None
    except StorageObjectAlreadyExistsError:
        _record_failure(db, reservation, WriteOutcome.KEY_CONFLICT, blocked=True)
        logger.warning("Ключ занят, нужна ручная сверка попытки %s", reservation.id)
        raise ServiceUnavailableError() from None
    except (StorageAccessError, InvalidStorageKeyError, FileTooLargeError, EmptyFileError):
        _record_failure(db, reservation, WriteOutcome.REJECTED)
        raise ServiceUnavailableError() from None
    except (StorageError, OSError):
        _record_failure(db, reservation, WriteOutcome.UNKNOWN)
        raise ServiceUnavailableError() from None
    if stored != StoredObject(reservation.key, info.size_bytes, info.content_type, info.sha256):
        _record_failure(db, reservation, WriteOutcome.UNKNOWN, blocked=True)
        logger.warning("Результат записи не совпадает с резервом попытки %s", reservation.id)
        raise ServiceUnavailableError()


def _finalize[Photo, Locked, Result](
    db: Session, request: UploadOperation[Photo, Locked, Result], reservation: Reservation,
    info: ImageInfo, settings: MediaSettings, request_hash: str,
) -> Result:
    inventory = request.lock_inventory(db)
    # В прежних контекстах конфликт ревизии имеет приоритет перед ошибками цели.
    if not isinstance(request, TargetVersion):
        _check_original_revision(request, inventory)
    locked = request.lock_target(db, inventory)
    if isinstance(request, TargetVersion):
        request.check_version(inventory, locked)
    entry = repository.get_attempt(db, request.actor_id, request.client_id, lock=True)
    now = db.scalar(select(func.clock_timestamp()))
    if (
        entry is None or entry.id != reservation.id or entry.attempt_token != reservation.token
        or entry.state != UploadState.PENDING or entry.lease_until <= now
        or not request.matches_target(entry) or entry.storage_key != reservation.key
        or entry.reserved_size_bytes != info.size_bytes or entry.expected_sha256 != info.sha256
        or entry.request_hash != request_hash
    ):
        raise UploadConflictError()
    request.check_quota(db, inventory.id, info.size_bytes, settings)
    unsettled = repository.unsettled_bytes(db, request.target.contract_id)
    if unsettled > settings.contract_max_unsettled_bytes:
        raise MediaQuotaError()

    metadata = request.fields.model_dump(include={
        "source", "captured_at", "angle_key", "latitude", "longitude",
    })
    photo = request.attach(db, inventory, locked, entry, {
        "id": entry.media_id, "storage_key": entry.storage_key,
        "uploaded_by_user_id": request.actor_id, "content_type": info.content_type,
        "size_bytes": info.size_bytes, "sha256": info.sha256,
        "width": info.width, "height": info.height, "received_at": now, **metadata,
    })
    entry.result_revision = (
        request.advance_version(db, inventory, locked, photo)
        if isinstance(request, TargetVersion)
        else revisions.bump_inventory_revision(inventory)
    )
    entry.state = UploadState.READY
    entry.write_outcome = WriteOutcome.CONFIRMED
    entry.lease_until = None
    db.flush()
    result = request.result(entry, photo)
    try:
        db.commit()
    except SQLAlchemyError:
        db.rollback()
        with Session(bind=db.get_bind()) as recovery:
            # Если commit успел пройти, возвращаем только доступное активное фото.
            try:
                replay = _replay(recovery, request, request_hash)
            except (UploadInProgressError, UploadConflictError):
                raise ServiceUnavailableError() from None
        if replay is not None:
            return replay
        raise ServiceUnavailableError() from None
    return result


def upload[Photo, Locked, Result](
    db: Session, request: UploadOperation[Photo, Locked, Result], source: BinaryIO,
    declared_mime: str | None,
    media_settings: MediaSettings, storage_settings: StorageSettings,
    storage_provider: Callable[[], StorageProvider],
) -> Result:
    _preflight(db, request)
    try:
        with prepare_image(source, storage_settings, declared_content_type=declared_mime) as (
            info, prepared,
        ):
            request_hash = request.fingerprint(info.sha256)
            replay = _replay(db, request, request_hash)
            if replay is not None:
                return replay
            storage = storage_provider()
            try:
                reservation = _reserve(db, request, request_hash, info, media_settings)
            except AppError:
                # Пока декодировали, конкурент мог завершить ту же операцию.
                replay = _replay(db, request, request_hash)
                if replay is not None:
                    return replay
                raise
            if reservation is None:
                replay = _replay(db, request, request_hash)
                if replay is not None:
                    return replay
                raise UploadConflictError()

            _write(db, storage, reservation, info, prepared, storage_settings.image_max_bytes)
            try:
                return _finalize(db, request, reservation, info, media_settings, request_hash)
            except Exception:
                db.rollback()
                _record_failure(db, reservation, WriteOutcome.CONFIRMED)
                raise
    except FileTooLargeError:
        raise MediaFileTooLargeError() from None
    except InvalidImageError:
        raise BusinessValidationError("Изображение не прошло проверку") from None
    except (StorageError, SQLAlchemyError, OSError):
        raise ServiceUnavailableError() from None


def delete_photo(
    db: Session, actor_id: UUID, media_id: UUID, expected_revision: int,
) -> DeleteResult:
    try:
        target, _ = repository.get_photo(db, actor_id, media_id)
        inventory = revisions.lock_inventory_for_edit(
            db, target.contract_id, actor_id, expected_revision,
        )
        target.lock(db, inventory.id)
        photo = db.scalar(
            select(MediaFile).where(MediaFile.id == media_id, target.photo_column == target.id)
            .execution_options(populate_existing=True),
        )
        if photo is None:
            raise NotFoundError()
        entry = repository.get_journal_for_photo(db, photo)
        db.delete(photo)
        queue_cleanup(db, entry, WriteOutcome.CONFIRMED)
        result = DeleteResult(id=media_id, inventory_revision=revisions.bump_inventory_revision(
            inventory,
        ))
        db.commit()
    except Exception:
        db.rollback()
        raise
    return result
