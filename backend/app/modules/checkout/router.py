"""Выезд и расчёт депозита."""

from tempfile import SpooledTemporaryFile
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Query, Request, Response
from sqlalchemy import select
from starlette.concurrency import run_in_threadpool

from app.core.exceptions import (
    NotFoundError,
    RateLimitedError,
    ServiceUnavailableError,
)
from app.integrations.storage.base import SPOOL_MEMORY_LIMIT
from app.integrations.storage.config import get_storage_settings
from app.integrations.storage.exceptions import StorageError
from app.modules.acts import service
from app.modules.acts.schemas import ActMutationResult
from app.modules.checkout import acts, capture, decisions, uploads, view
from app.modules.checkout import schemas as dto
from app.modules.checkout.models import Checkout, CheckoutEvent, CheckoutPhoto
from app.modules.checkout.state import load, lookup, require
from app.modules.inventory.schemas import MAX_REVISION, InventoryApiError
from app.modules.media import service as media
from app.modules.media.config import EXTENSIONS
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
    tags=["Checkout"],
    responses={n: {"model": InventoryApiError} for n in (401, 403, 404, 409, 422, 503)},
)
BASE = "/contracts/{contract_id}/checkout"
TASK = BASE + "/tasks/{task_id}"
FINDING = BASE + "/findings/{finding_id}"


class Filters(dto.Page):
    room_id: UUID | None = None
    item_id: UUID | None = None
    finding_state: Literal[
        "PENDING_OWNER", "PENDING_TENANT", "DISPUTED", "AGREED", "DISAGREEMENT",
    ] | None = None


@router.get(BASE)
def details(contract_id: UUID, db: Db, actor: Actor) -> dto.Card:
    return view.card(load(db, actor.id, contract_id))


@router.get(BASE + "/deposit")
def deposit(contract_id: UUID, db: Db, actor: Actor) -> dto.Deposit:
    return view.deposit(load(db, actor.id, contract_id))


@router.get(BASE + "/events")
def events(contract_id: UUID, db: Db, actor: Actor,
           page: Annotated[dto.Page, Query()]) -> dto.EventPage:
    state = load(db, actor.id, contract_id)
    require(state.obj)
    rows = list(state.rows(CheckoutEvent, CheckoutEvent.checkout_version).values())
    return dict(**page.model_dump(), total=len(rows), checkout_version=state.obj.version,
                items=[view.fields(e) for e in rows[page.offset:page.offset + page.limit]])


@router.get(TASK)
def task(contract_id: UUID, task_id: UUID, db: Db, actor: Actor) -> dto.TaskDetails:
    state = load(db, actor.id, contract_id)
    row = lookup(state.tasks, task_id)
    return dict(**view.pairs(state, [row])[0], checkout_version=state.obj.version)


@router.get(BASE + "/tasks")
@router.get(BASE + "/comparison")
def pairs(contract_id: UUID, db: Db, actor: Actor, page: Annotated[Filters, Query()],
          request: Request) -> dto.TaskPage:
    state = load(db, actor.id, contract_id)
    require(state.obj and state.obj.status != "SCHEDULED")
    if page.room_id and not any(t.room_id == page.room_id for t in state.tasks.values()):
        raise NotFoundError()
    if page.item_id and not any(t.item_id == page.item_id for t in state.tasks.values()):
        raise NotFoundError()
    if request.url.path.endswith("/comparison"):
        require(state.obj.status in ("IN_REVIEW", "COMPLETED"))
    keys = {f.task_id for f in state.findings.values() if f.state == page.finding_state}
    rows = [t for t in state.tasks.values() if (not page.room_id or t.room_id == page.room_id)
            and (not page.item_id or page.item_id == t.item_id)
            and (not page.finding_state or t.id in keys)]
    return dict(limit=page.limit, offset=page.offset, total=len(rows), **view.summary(state),
                items=view.pairs(state, rows[page.offset:page.offset + page.limit]))


@router.post("/contracts/{contract_id}/acts/move-out/prepare")
def prepare(contract_id: UUID, body: dto.Command, db: Db, actor: Actor) -> ActMutationResult:
    return acts.prepare(db, actor.id, contract_id, body)


def _change(db, actor, contract, action, body, task_id=None, finding_id=None, media_id=None):
    with service.mutation(db):
        state = load(db, actor, contract, owner=action == "RESCHEDULE")
        if action in ("START", "RESCHEDULE"):
            state.schedule(body, action == "START")
        elif action in ("DELETE", "SUBMIT", "RETAKE"):
            capture.change(state, action, body, task_id, media_id)
        else:
            finding_id = decisions.change(state, action, body, task_id, finding_id)
        db.flush()
        current = load(db, actor, contract)
        view.settlement(current)
        if media_id:
            return dict(id=media_id, checkout_version=current.obj.version)
        result = view.card(current)
        if finding_id:
            result["finding"] = view.fields(current.findings[finding_id])
        return result


@router.delete(TASK + "/photos/{media_id}")
def remove(contract_id: UUID, task_id: UUID, media_id: UUID, db: Db, actor: Actor,
           expected_version: Annotated[int, Query(ge=1, le=MAX_REVISION)]) -> dto.Deleted:
    body = dto.Command(expected_version=expected_version)
    return _change(db, actor.id, contract_id, "DELETE", body,
                   task_id, media_id=media_id)


@router.post(BASE + "/start")
def start(contract_id: UUID, db: Db, actor: Actor, body: dto.Start) -> dto.Card:
    return _change(db, actor.id, contract_id, "START", body)


@router.post(BASE + "/reschedule")
def reschedule(contract_id: UUID, db: Db, actor: Actor, body: dto.Schedule) -> dto.Card:
    return _change(db, actor.id, contract_id, "RESCHEDULE", body)


@router.post(BASE + "/submit")
def submit(contract_id: UUID, db: Db, actor: Actor, body: dto.Command) -> dto.Card:
    return _change(db, actor.id, contract_id, "SUBMIT", body)


@router.post(BASE + "/retake")
def retake(contract_id: UUID, db: Db, actor: Actor, body: dto.Retake) -> dto.Card:
    return _change(db, actor.id, contract_id, "RETAKE", body)


@router.post(TASK + "/findings", status_code=201)
def findings(contract_id: UUID, db: Db, actor: Actor, body: dto.Finding,
             task_id: UUID) -> dto.Decision:
    return _change(db, actor.id, contract_id, "FINDING", body,
                   task_id=task_id)


@router.post(FINDING + "/proposal")
def proposal(contract_id: UUID, db: Db, actor: Actor, body: dto.Proposal,
             finding_id: UUID) -> dto.Decision:
    return _change(db, actor.id, contract_id, "PROPOSAL", body,
                   finding_id=finding_id)


@router.post(FINDING + "/respond")
def respond(contract_id: UUID, db: Db, actor: Actor, body: dto.Response,
             finding_id: UUID) -> dto.Decision:
    return _change(db, actor.id, contract_id, "RESPOND", body,
                   finding_id=finding_id)


@router.post(FINDING + "/record-disagreement")
def record_disagreement(contract_id: UUID, db: Db, actor: Actor, body: dto.Reason,
             finding_id: UUID) -> dto.Decision:
    return _change(db, actor.id, contract_id, "RECORD_DISAGREEMENT", body,
                   finding_id=finding_id)


@router.post(FINDING + "/reopen")
def reopen(contract_id: UUID, db: Db, actor: Actor, body: dto.Reason,
             finding_id: UUID) -> dto.Decision:
    return _change(db, actor.id, contract_id, "REOPEN", body,
                   finding_id=finding_id)


@router.post(TASK + "/reviewed")
def reviewed(contract_id: UUID, db: Db, actor: Actor, body: dto.Review,
             task_id: UUID) -> dto.Card:
    return _change(db, actor.id, contract_id, "REVIEWED", body,
                   task_id=task_id)


def _form(model):
    schema = model.model_json_schema()
    definitions = schema.pop("$defs", {})
    if "PhotoSource" in definitions:
        schema["properties"]["source"] = definitions["PhotoSource"]
    schema["properties"]["file"] = {"type": "string", "format": "binary"}
    schema["required"].append("file")
    return {
        "requestBody": {"required": True, "content": {"multipart/form-data": {"schema": schema}}},
    }


@router.post(
    TASK + "/photos", status_code=201, openapi_extra=_form(dto.Capture),
    responses={n: {"model": InventoryApiError} for n in (413, 415, 429)},
)
async def add_photos(contract_id: UUID, task_id: UUID, request: Request, actor: Actor,
                     db: Db, settings: Settings, storage: StorageFactory) -> dto.UploadResult:
    return await _upload(db, actor.id, contract_id, request, settings, storage,
                         dto.Capture, task_id=task_id)


@router.post(
    FINDING + "/evidence", status_code=201, openapi_extra=_form(dto.Evidence),
    responses={n: {"model": InventoryApiError} for n in (413, 415, 429)},
)
async def add_evidence(contract_id: UUID, finding_id: UUID, request: Request, actor: Actor,
                     db: Db, settings: Settings, storage: StorageFactory) -> dto.UploadResult:
    return await _upload(db, actor.id, contract_id, request, settings, storage,
                         dto.Evidence, finding_id=finding_id)


async def _upload(db, actor_id, contract_id, request, settings, storage, model,
                  task_id=None, finding_id=None):
    target = await run_in_threadpool(
        uploads.resolve, db, actor_id, contract_id, task_id, finding_id,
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
                model, {},
            )
            command = uploads.Upload(actor_id, *target, finding_id, fields)
            return await run_in_threadpool(
                media.upload, db, command, file, mime, settings, config, storage,
            )
    finally:
        slots.release()


@router.get(
    "/checkout-media/{media_id}/content", response_class=Response,
    responses={200: {"content": {
        mime: {"schema": {"type": "string", "format": "binary"}} for mime in EXTENSIONS
    }}},
)
def content(media_id: UUID, db: Db, actor: Actor, storage: StorageFactory) -> Response:
    try:
        row = db.execute(
            select(CheckoutPhoto, Checkout.contract_id)
            .join(Checkout, Checkout.id == CheckoutPhoto.checkout_id)
            .where(CheckoutPhoto.id == media_id),
        ).one_or_none()
        if not row:
            raise NotFoundError()
        photo, contract = row
        state = load(db, actor.id, contract)
        photo = lookup(state.photos, media_id)
        if not photo.sealed_at and actor.id != photo.uploaded_by_user_id:
            raise NotFoundError()
        key, size = photo.storage_key, photo.size_bytes
        mime, digest = photo.content_type, photo.sha256
    finally:
        db.rollback()
    return open_photo_content(storage, media_id=media_id, key=key, size=size, mime=mime,
                              digest=digest)
