"""HTTP API согласования исходной описи."""

from tempfile import SpooledTemporaryFile
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Query, Request, Response
from starlette.concurrency import run_in_threadpool

from app.core.exceptions import RateLimitedError, ServiceUnavailableError
from app.integrations.storage.base import SPOOL_MEMORY_LIMIT
from app.integrations.storage.config import get_storage_settings
from app.integrations.storage.exceptions import StorageError
from app.modules.contracts.enums import ContractRole
from app.modules.contracts.permissions import require_contract_role
from app.modules.inventory.enums import ItemCondition
from app.modules.media import service as media_service
from app.modules.media.config import EXTENSIONS
from app.modules.media.enums import PhotoSource, TargetKind
from app.modules.media.multipart import read_upload_fields
from app.modules.media.repository import Target
from app.modules.media.router import (
    _READ_ERRORS,
    _UPLOAD_ERRORS,
    Actor,
    Db,
    Settings,
    StorageFactory,
    open_photo_content,
    upload_slots,
)
from app.modules.reviews import repository, schemas, service
from app.modules.reviews.evidence import ReviewUpload

router = APIRouter(tags=["Reviews"], responses=_READ_ERRORS)
_PREFIX = "/contracts/{contract_id}/inventory"
_LIMIT = Annotated[int, Query(ge=1, le=100)]
_OFFSET = Annotated[int, Query(ge=0)]
_CONFLICT = {409: {
    **_UPLOAD_ERRORS[409],
    "description": "Недопустимое состояние, неготовая опись, устаревшая ревизия или раунд, "
                   "решённый предмет, открытый спор в комнате либо конфликт загрузки",
}}
_EVIDENCE_ERRORS = _UPLOAD_ERRORS | _CONFLICT
_TEXT_LIMITS = {"comment": 8000, "description": 16000, "proposed_changes": 50 * 1024}


def _form_schema(fields: type[schemas.ReviewUploadFields]) -> dict:
    schema = fields.model_json_schema()
    schema.pop("$defs", None)
    props = schema["properties"]
    props["source"] = {"type": "string", "enum": list(PhotoSource)}
    props["file"] = {"type": "string", "format": "binary"}
    if "condition" in props:
        props["condition"] = {"type": "string", "enum": list(ItemCondition)}
    if "proposed_changes" in props:
        props["proposed_changes"] = {
            "type": "string", "description": "JSON-объект с полями condition и description",
        }
    schema["required"].append("file")
    return {
        "requestBody": {"required": True, "content": {"multipart/form-data": {"schema": schema}}},
    }


@router.get(_PREFIX + "/review")
def get_review(contract_id: UUID, db: Db, actor: Actor) -> schemas.ReviewDetails:
    return service.read_current(db, actor.id, contract_id)


@router.get(_PREFIX + "/reviews")
def get_history(
    contract_id: UUID, db: Db, actor: Actor, limit: _LIMIT = 20, offset: _OFFSET = 0,
) -> schemas.RoundList:
    return service.read_history(db, actor.id, contract_id, limit, offset)


@router.get(_PREFIX + "/reviews/{review_id}")
def get_round(contract_id: UUID, review_id: UUID, db: Db, actor: Actor) -> schemas.RoundDetails:
    return service.read_round(db, actor.id, contract_id, review_id)


@router.post(_PREFIX + "/review/submit", status_code=201, responses=_CONFLICT)
def submit(
    contract_id: UUID, body: schemas.InventoryCommand, db: Db, actor: Actor,
) -> schemas.RoundResult:
    return service.submit(db, actor.id, contract_id, body)


@router.post(_PREFIX + "/review/return-to-draft", responses=_CONFLICT)
def return_to_draft(
    contract_id: UUID, body: schemas.ReturnCommand, db: Db, actor: Actor,
) -> schemas.RoundResult:
    return service.return_to_draft(db, actor.id, contract_id, body)


@router.post(_PREFIX + "/review/items/{item_id}/confirm", responses=_CONFLICT)
def confirm(
    contract_id: UUID, item_id: UUID, body: schemas.RoundCommand, db: Db, actor: Actor,
) -> schemas.ItemResult:
    return service.confirm(db, actor.id, contract_id, item_id, body)


@router.post(_PREFIX + "/review/rooms/{room_id}/confirm", responses=_CONFLICT)
def confirm_room(
    contract_id: UUID, room_id: UUID, body: schemas.RoundCommand, db: Db, actor: Actor,
) -> schemas.RoomResult:
    return service.confirm_room(db, actor.id, contract_id, room_id, body)


@router.post(_PREFIX + "/review/items/{item_id}/resolve", responses=_CONFLICT)
def resolve(
    contract_id: UUID, item_id: UUID, body: schemas.ResolveCommand, db: Db, actor: Actor,
) -> schemas.ItemResult:
    return service.resolve(db, actor.id, contract_id, item_id, body)


def _require_tenant(db: Db, actor_id: UUID, contract_id: UUID) -> None:
    try:
        require_contract_role(db, contract_id, actor_id, ContractRole.TENANT)
    finally:
        db.rollback()


async def _upload(
    request: Request, db: Db, actor: Actor, target: Target, settings: Settings,
    storage: StorageFactory, model: type[schemas.DisputeFields] | type[schemas.AdditionFields],
) -> schemas.EvidenceResult:
    actor_id = actor.id
    await run_in_threadpool(_require_tenant, db, actor_id, target.contract_id)
    slots = upload_slots(settings.max_concurrent_uploads)
    if not slots.acquire(blocking=False):
        raise RateLimitedError(1)
    try:
        try:
            storage_settings = await run_in_threadpool(get_storage_settings)
        except StorageError:
            raise ServiceUnavailableError() from None
        with SpooledTemporaryFile(max_size=SPOOL_MEMORY_LIMIT, mode="w+b") as file:
            fields, mime = await read_upload_fields(
                request, file, storage_settings.image_max_bytes, settings.receive_timeout_seconds,
                model, _TEXT_LIMITS,
            )
            command = ReviewUpload(actor_id, target, fields)
            return await run_in_threadpool(
                media_service.upload, db, command, file, mime, settings, storage_settings, storage,
            )
    finally:
        slots.release()


@router.post(
    _PREFIX + "/review/items/{item_id}/dispute", status_code=201, responses=_EVIDENCE_ERRORS,
    openapi_extra=_form_schema(schemas.DisputeFields),
)
async def dispute(
    contract_id: UUID, item_id: UUID, request: Request, db: Db, actor: Actor,
    settings: Settings, storage: StorageFactory,
) -> schemas.EvidenceResult:
    return await _upload(
        request, db, actor, Target(contract_id, TargetKind.ITEM, item_id),
        settings, storage, schemas.DisputeFields,
    )


@router.post(
    _PREFIX + "/review/rooms/{room_id}/items", status_code=201, responses=_EVIDENCE_ERRORS,
    openapi_extra=_form_schema(schemas.AdditionFields),
)
async def add_item(
    contract_id: UUID, room_id: UUID, request: Request, db: Db, actor: Actor,
    settings: Settings, storage: StorageFactory,
) -> schemas.EvidenceResult:
    return await _upload(
        request, db, actor, Target(contract_id, TargetKind.ROOM, room_id),
        settings, storage, schemas.AdditionFields,
    )


@router.get(
    "/review-evidence/{media_id}/content", response_class=Response,
    responses={200: {"content": {
        mime: {"schema": {"type": "string", "format": "binary"}} for mime in EXTENSIONS
    }}},
)
def evidence_content(media_id: UUID, db: Db, actor: Actor, storage: StorageFactory) -> Response:
    try:
        photo = repository.evidence_for_reader(db, actor.id, media_id)
        key, size = photo.storage_key, photo.size_bytes
        mime, digest = photo.content_type, photo.sha256
    finally:
        db.rollback()
    return open_photo_content(
        storage, media_id=media_id, key=key, size=size, mime=mime, digest=digest,
    )
