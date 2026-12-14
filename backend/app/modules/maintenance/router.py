"""Заявки, фотографии и история имущества по договору."""

from tempfile import SpooledTemporaryFile
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Query, Request, Response
from starlette.concurrency import run_in_threadpool

from app.core.exceptions import NotFoundError, RateLimitedError, ServiceUnavailableError
from app.integrations.storage.base import SPOOL_MEMORY_LIMIT
from app.integrations.storage.config import get_storage_settings
from app.integrations.storage.exceptions import StorageError
from app.modules.inventory.schemas import MAX_REVISION, InventoryApiError
from app.modules.maintenance import evidence, history, repository, service
from app.modules.maintenance import schemas as dto
from app.modules.maintenance.enums import Action, Phase
from app.modules.maintenance.models import MaintenancePhoto, MaintenanceRequest
from app.modules.media import service as media
from app.modules.media.config import EXTENSIONS
from app.modules.media.enums import PhotoSource
from app.modules.media.multipart import read_upload_fields
from app.modules.media.router import (
    Actor,
    Db,
    Settings,
    StorageFactory,
    open_photo_content,
    upload_slots,
)

router = APIRouter(
    tags=["Maintenance"],
    responses={n: {"model": InventoryApiError} for n in (401, 403, 404, 409, 422, 503)},
)
BASE = "/contracts/{contract_id}/maintenance"
REQUESTS = BASE + "/requests"
ITEM = REQUESTS + "/{request_id}"
Version = Annotated[int, Query(ge=1, le=MAX_REVISION)]
Page = Annotated[dto.Pagination, Query()]


@router.post(REQUESTS, status_code=201)
def create(contract_id: UUID, body: dto.CreateDraft, db: Db, actor: Actor) -> dto.Details:
    return service.create(db, actor.id, contract_id, body)


@router.get(REQUESTS)
def requests(contract_id: UUID, filters: Annotated[dto.Filters, Query()],
             db: Db, actor: Actor) -> dto.Page[dto.Summary]:
    return history.list_requests(db, actor.id, contract_id, filters)


@router.get(ITEM)
def details(contract_id: UUID, request_id: UUID, db: Db, actor: Actor) -> dto.Details:
    return service.read(db, actor.id, contract_id, request_id)


@router.delete(ITEM)
def cancel(contract_id: UUID, request_id: UUID, expected_version: Version,
           db: Db, actor: Actor) -> dto.Details:
    return service.mutate(db, actor.id, contract_id, request_id, Action.CANCEL,
                          dto.Command(expected_version=expected_version))


@router.delete(ITEM + "/photos/{media_id}")
def remove(contract_id: UUID, request_id: UUID, media_id: UUID, expected_version: Version,
           db: Db, actor: Actor) -> dto.Details:
    return service.mutate(db, actor.id, contract_id, request_id, Action.REMOVE_BEFORE,
                          dto.Command(expected_version=expected_version), media_id)


@router.patch(ITEM)
def edit(contract_id: UUID, request_id: UUID, body: dto.UpdateDraft,
           db: Db, actor: Actor) -> dto.Details:
    return service.mutate(db, actor.id, contract_id, request_id, Action.EDIT_DRAFT, body)


@router.post(ITEM + "/submit")
def submit(contract_id: UUID, request_id: UUID, body: dto.ChooseOption,
           db: Db, actor: Actor) -> dto.Details:
    return service.mutate(db, actor.id, contract_id, request_id, Action.SUBMIT, body)


@router.post(ITEM + "/repair-option")
def change_option(contract_id: UUID, request_id: UUID, body: dto.ChooseOption,
           db: Db, actor: Actor) -> dto.Details:
    return service.mutate(db, actor.id, contract_id, request_id, Action.CHOOSE_OPTION, body)


@router.post(ITEM + "/respond")
def respond(contract_id: UUID, request_id: UUID, body: dto.Respond,
           db: Db, actor: Actor) -> dto.Details:
    return service.mutate(db, actor.id, contract_id, request_id, Action.RESPOND, body)


@router.post(ITEM + "/comments")
def comment(contract_id: UUID, request_id: UUID, body: dto.AddComment,
           db: Db, actor: Actor) -> dto.Details:
    return service.mutate(db, actor.id, contract_id, request_id, Action.COMMENT, body)


@router.post(ITEM + "/resolve")
def resolve(contract_id: UUID, request_id: UUID, body: dto.Resolve,
           db: Db, actor: Actor) -> dto.Details:
    return service.mutate(db, actor.id, contract_id, request_id, Action.RESOLVE, body)


@router.post(ITEM + "/close")
def close(contract_id: UUID, request_id: UUID, body: dto.Close,
           db: Db, actor: Actor) -> dto.Details:
    return service.mutate(db, actor.id, contract_id, request_id, Action.CLOSE, body)


@router.get(ITEM + "/events")
def events(contract_id: UUID, request_id: UUID, params: Page,
           db: Db, actor: Actor) -> dto.Page[dto.Event]:
    return history.get_maintenance_history(db, actor.id, contract_id, params, request_id)


@router.get(BASE + "/history")
def contract_history(contract_id: UUID, params: Page, db: Db, actor: Actor) -> dto.Page[dto.Event]:
    return history.get_maintenance_history(db, actor.id, contract_id, params)


@router.get(BASE + "/items/{item_id}/history")
def item_history(contract_id: UUID, item_id: UUID, params: Page,
                 db: Db, actor: Actor) -> dto.ItemHistory:
    return history.list_item_observations(db, actor.id, contract_id, item_id, params)


def _form():
    schema = evidence.PhotoFields.model_json_schema()
    schema.pop("$defs", None)
    for key, enum in (("phase", Phase), ("source", PhotoSource)):
        schema["properties"][key] = {"type": "string", "enum": list(enum)}
    schema["properties"]["file"] = {"type": "string", "format": "binary"}
    schema["required"].append("file")
    return {
        "requestBody": {"required": True, "content": {"multipart/form-data": {"schema": schema}}},
    }


@router.post(
    ITEM + "/photos", status_code=201, openapi_extra=_form(),
    responses={n: {"model": InventoryApiError} for n in (413, 415, 429)},
)
async def upload(contract_id: UUID, request_id: UUID, request: Request, actor: Actor,
                 db: Db, settings: Settings, storage: StorageFactory) -> dto.UploadResult:
    actor_id = actor.id
    target, revision = await run_in_threadpool(
        evidence.read_target, db, actor_id, contract_id, request_id,
    )
    slots = upload_slots(settings.max_concurrent_uploads)
    if not slots.acquire(blocking=False):
        raise RateLimitedError(1)
    try:
        try:
            config = await run_in_threadpool(get_storage_settings)
        except StorageError:
            raise ServiceUnavailableError() from None
        with SpooledTemporaryFile(max_size=SPOOL_MEMORY_LIMIT, mode="w+b") as file:
            fields, mime = await read_upload_fields(
                request, file, config.image_max_bytes, settings.receive_timeout_seconds,
                evidence.PhotoFields, {},
            )
            command = evidence.MaintenanceUpload(actor_id, target, request_id, revision, fields)
            return await run_in_threadpool(
                media.upload, db, command, file, mime, settings, config, storage,
            )
    finally:
        slots.release()


@router.get(
    "/maintenance-photos/{media_id}/content", response_class=Response,
    responses={200: {"content": {
        mime: {"schema": {"type": "string", "format": "binary"}} for mime in EXTENSIONS
    }}},
)
def content(media_id: UUID, db: Db, actor: Actor, storage: StorageFactory) -> Response:
    try:
        row = db.execute(
            repository.visible(actor.id)
            .join(MaintenancePhoto, MaintenancePhoto.request_id == MaintenanceRequest.id)
            .where(MaintenancePhoto.id == media_id).add_columns(MaintenancePhoto),
        ).one_or_none()
        if row is None:
            raise NotFoundError()
        photo = row[1]
        key, size = photo.storage_key, photo.size_bytes
        mime, digest = photo.content_type, photo.sha256
    finally:
        db.rollback()
    return open_photo_content(storage, media_id=media_id, key=key, size=size, mime=mime,
                              digest=digest)
