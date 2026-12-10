"""Авторизованные HTTP-операции с фотографиями описи."""

import logging
from collections.abc import Callable
from functools import lru_cache
from tempfile import SpooledTemporaryFile
from threading import BoundedSemaphore
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request, Response
from sqlalchemy.orm import Session
from starlette.concurrency import run_in_threadpool

from app.core.exceptions import RateLimitedError, ServiceUnavailableError
from app.db.session import get_db
from app.integrations.storage.base import SPOOL_MEMORY_LIMIT, StorageProvider
from app.integrations.storage.config import get_storage_settings
from app.integrations.storage.dependencies import get_storage_provider
from app.integrations.storage.exceptions import StorageError
from app.modules.auth.dependencies import get_current_user
from app.modules.inventory.schemas import MAX_REVISION, InventoryApiError
from app.modules.media import repository, service
from app.modules.media.config import EXTENSIONS, MediaSettings, get_media_settings
from app.modules.media.enums import PhotoSource, TargetKind
from app.modules.media.http import PhotoContentResponse
from app.modules.media.multipart import read_upload
from app.modules.media.repository import Target
from app.modules.media.schemas import (
    DeleteResult,
    PhotoDetails,
    PhotoList,
    UploadFields,
    UploadResult,
)
from app.modules.users.models import User

logger = logging.getLogger(__name__)
router = APIRouter(tags=["Media"])

Actor = Annotated[User, Depends(get_current_user)]
Db = Annotated[Session, Depends(get_db)]
Settings = Annotated[MediaSettings, Depends(get_media_settings)]
Limit = Annotated[int, Query(ge=1, le=100)]
Offset = Annotated[int, Query(ge=0)]
ExpectedRevision = Annotated[int, Query(ge=1, le=MAX_REVISION)]

_ROOM_PATH = "/contracts/{contract_id}/inventory/rooms/{room_id}/photos"
_ITEM_PATH = "/contracts/{contract_id}/inventory/items/{item_id}/photos"
_READ_ERRORS = {
    code: {"model": InventoryApiError}
    for code in (401, 403, 404, 422, 503)
}
_UPLOAD_ERRORS = _READ_ERRORS | {
    409: {
        "model": InventoryApiError,
        "description": "INVALID_STATE, INVENTORY_REVISION_CONFLICT, MEDIA_UPLOAD_IN_PROGRESS, "
                       "MEDIA_UPLOAD_CONFLICT или MEDIA_QUOTA_EXCEEDED",
    },
    413: {"model": InventoryApiError, "description": "MEDIA_FILE_TOO_LARGE"},
    415: {"model": InventoryApiError, "description": "MEDIA_UNSUPPORTED_TYPE"},
    429: {"model": InventoryApiError, "description": "RATE_LIMITED"},
}


def _form_schema() -> dict:
    schema = UploadFields.model_json_schema()
    schema.pop("$defs", None)
    schema["properties"]["source"] = {"type": "string", "enum": list(PhotoSource)}
    schema["properties"]["file"] = {"type": "string", "format": "binary"}
    schema["required"].append("file")
    return {
        "requestBody": {"required": True, "content": {"multipart/form-data": {"schema": schema}}},
    }


def get_storage_factory() -> Callable[[], StorageProvider]:
    # Провайдер создаётся только после проверки доступа и только для storage I/O.
    return get_storage_provider


StorageFactory = Annotated[Callable[[], StorageProvider], Depends(get_storage_factory)]


@lru_cache
def upload_slots(size: int) -> BoundedSemaphore:
    return BoundedSemaphore(size)


async def _upload(
    request: Request, db: Db, actor: Actor, target: Target, settings: Settings,
    storage: StorageFactory,
) -> UploadResult:
    actor_id = actor.id
    await run_in_threadpool(service.check_target_read, db, actor_id, target)
    slots = upload_slots(settings.max_concurrent_uploads)
    if not slots.acquire(blocking=False):
        raise RateLimitedError(1)
    try:
        try:
            storage_settings = await run_in_threadpool(get_storage_settings)
        except StorageError:
            raise ServiceUnavailableError() from None
        with SpooledTemporaryFile(max_size=SPOOL_MEMORY_LIMIT, mode="w+b") as file:
            fields, mime = await read_upload(
                request, file, storage_settings.image_max_bytes, settings.receive_timeout_seconds,
            )
            command = service.UploadRequest(actor_id, target, fields)
            return await run_in_threadpool(
                service.upload, db, command, file, mime, settings, storage_settings, storage,
            )
    finally:
        slots.release()


@router.post(_ROOM_PATH, status_code=201, responses=_UPLOAD_ERRORS, openapi_extra=_form_schema())
async def upload_room(
    contract_id: UUID, room_id: UUID, request: Request, db: Db, actor: Actor,
    settings: Settings, storage: StorageFactory,
) -> UploadResult:
    return await _upload(request, db, actor, Target(contract_id, TargetKind.ROOM, room_id),
                         settings, storage)


@router.post(_ITEM_PATH, status_code=201, responses=_UPLOAD_ERRORS, openapi_extra=_form_schema())
async def upload_item(
    contract_id: UUID, item_id: UUID, request: Request, db: Db, actor: Actor,
    settings: Settings, storage: StorageFactory,
) -> UploadResult:
    return await _upload(request, db, actor, Target(contract_id, TargetKind.ITEM, item_id),
                         settings, storage)


@router.get(_ROOM_PATH, responses=_READ_ERRORS)
def list_room(
    contract_id: UUID, room_id: UUID, db: Db, actor: Actor, limit: Limit = 20, offset: Offset = 0,
) -> PhotoList:
    return repository.list_photos(db, actor.id, Target(contract_id, TargetKind.ROOM, room_id),
                                  limit, offset)


@router.get(_ITEM_PATH, responses=_READ_ERRORS)
def list_item(
    contract_id: UUID, item_id: UUID, db: Db, actor: Actor, limit: Limit = 20, offset: Offset = 0,
) -> PhotoList:
    return repository.list_photos(db, actor.id, Target(contract_id, TargetKind.ITEM, item_id),
                                  limit, offset)


@router.get("/media/{media_id}", responses=_READ_ERRORS)
def get_metadata(media_id: UUID, db: Db, actor: Actor) -> PhotoDetails:
    _, photo = repository.get_photo(db, actor.id, media_id)
    return PhotoDetails.model_validate(photo)


@router.get(
    "/media/{media_id}/content", response_class=Response,
    responses=_READ_ERRORS | {
        200: {
            "content": {mime: {"schema": {"type": "string", "format": "binary"}}
                        for mime in EXTENSIONS},
        },
    },
)
def get_content(media_id: UUID, db: Db, actor: Actor, storage: StorageFactory) -> Response:
    try:
        _, photo = repository.get_photo(db, actor.id, media_id)
        key, size = photo.storage_key, photo.size_bytes
        mime, digest = photo.content_type, photo.sha256
    finally:
        db.rollback()
    return open_photo_content(storage, media_id=media_id, key=key, size=size, mime=mime,
                              digest=digest)


def open_photo_content(
    storage: StorageFactory, *, media_id: UUID, key: str, size: int, mime: str, digest: str,
) -> PhotoContentResponse:
    try:
        stream = storage().open(key)
    except (StorageError, OSError):
        logger.warning("Не удалось открыть объект фотографии %s", media_id)
        raise ServiceUnavailableError() from None
    return PhotoContentResponse(
        stream, media_id=media_id, size=size, content_type=mime,
        extension=EXTENSIONS[mime], expected_sha256=digest,
    )


@router.delete(
    "/media/{media_id}",
    responses=_READ_ERRORS | {
        409: {"model": InventoryApiError, "description": "INVALID_STATE или конфликт ревизии"},
    },
)
def delete_photo(
    media_id: UUID, db: Db, actor: Actor, expected_revision: ExpectedRevision,
) -> DeleteResult:
    return service.delete_photo(db, actor.id, media_id, expected_revision)
