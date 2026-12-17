"""Осмотры и ручное сравнение кадров."""

from tempfile import SpooledTemporaryFile
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Query, Request, Response
from sqlalchemy import func, select
from starlette.concurrency import run_in_threadpool

from app.core.exceptions import (
    InvalidStateError,
    NotFoundError,
    RateLimitedError,
    ServiceUnavailableError,
)
from app.integrations.storage.base import SPOOL_MEMORY_LIMIT
from app.integrations.storage.config import get_storage_settings
from app.integrations.storage.exceptions import StorageError
from app.modules.inspections import evidence, reports, repository, service
from app.modules.inspections import schemas as dto
from app.modules.inspections.models import Inspection, InspectionPhoto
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
    tags=["Inspections"],
    responses={n: {"model": InventoryApiError} for n in (401, 403, 404, 409, 422, 503)},
)
BASE = "/contracts/{contract_id}/inspections"
ITEM = BASE + "/{inspection_id}"
TASK = ITEM + "/tasks/{task_id}"
Tasks = Annotated[dto.Tasks, Query()]


@router.post(BASE, status_code=201)
def create(contract_id: UUID, body: dto.Create, db: Db, actor: Actor) -> dto.Card:
    return service.create(db, actor.id, contract_id, body)


@router.get(BASE, response_model=dto.CardPage)
def inspections(contract_id: UUID, filters: Annotated[dto.Filters, Query()], db: Db, actor: Actor):
    repository.access(db, actor.id, contract_id)
    query = select(Inspection).where(Inspection.contract_id == contract_id)
    if filters.status:
        query = query.where(Inspection.status == filters.status)
    total = db.scalar(select(func.count()).select_from(query.subquery()))
    rows = db.scalars(query.order_by(Inspection.requested_at.desc(), Inspection.id.desc())
                      .offset(filters.offset).limit(filters.limit))
    return dict(items=[repository.View(db, o, actor.id).card() for o in rows],
                total=total, limit=filters.limit, offset=filters.offset)


def _view(db, actor, contract, iid):
    return repository.View(db, repository.get(db, actor, contract, iid), actor)


@router.get(ITEM)
def details(contract_id: UUID, inspection_id: UUID, db: Db, actor: Actor) -> dto.Card:
    return _view(db, actor.id, contract_id, inspection_id).card()


def _page(view, params):
    rooms = {r.inventory_room_id for r in view.rooms.values()}
    if params.room_id and params.room_id not in rooms:
        raise NotFoundError()
    rows = [t for t in view.tasks.values() if not params.room_id
            or view.rooms[t.inspection_room_id].inventory_room_id == params.room_id]
    return dict(
        items=[view.pair(t) for t in rows[params.offset:params.offset + params.limit]],
        total=len(rows), limit=params.limit, offset=params.offset,
        inspection_id=view.obj.id, inspection_version=view.obj.version,
        progress=view.card().progress,
    )


@router.get(ITEM + "/tasks", response_model=dto.TaskPage)
def tasks(contract_id: UUID, inspection_id: UUID, params: Tasks, db: Db, actor: Actor):
    return _page(_view(db, actor.id, contract_id, inspection_id), params)


@router.get(TASK, response_model=dto.TaskDetails)
def task(contract_id: UUID, inspection_id: UUID, task_id: UUID, db: Db, actor: Actor):
    view = _view(db, actor.id, contract_id, inspection_id)
    return dict(inspection_id=inspection_id, inspection_version=view.obj.version,
                **view.pair(view.task(task_id), history=True))


@router.get(ITEM + "/comparison", response_model=dto.TaskPage)
def comparison(contract_id: UUID, inspection_id: UUID, params: Tasks, db: Db, actor: Actor):
    view = _view(db, actor.id, contract_id, inspection_id)
    if view.obj.status not in ("SUBMITTED", "COMPLETED"):
        raise InvalidStateError()
    return _page(view, params)


@router.get(ITEM + "/report", response_model=dto.Report)
def report(contract_id: UUID, inspection_id: UUID, db: Db, actor: Actor):
    return reports.report(repository.get(db, actor.id, contract_id, inspection_id))


@router.delete(TASK + "/photos/{media_id}", response_model=dto.Deleted)
def remove(contract_id: UUID, inspection_id: UUID, task_id: UUID, media_id: UUID,
           expected_version: Annotated[int, Query(ge=1, le=MAX_REVISION)], db: Db, actor: Actor):
    return service.mutate(db, actor.id, contract_id, inspection_id, "DELETE",
                          dto.Command(expected_version=expected_version), task_id, media_id)


@router.put(TASK + "/assessment")
def assessment(contract_id: UUID, inspection_id: UUID, task_id: UUID, body: dto.Assessment,
               db: Db, actor: Actor) -> dto.Card:
    return service.mutate(db, actor.id, contract_id, inspection_id, "ASSESS", body, task_id)


@router.post(ITEM + "/start")
def start(contract_id: UUID, inspection_id: UUID, body: dto.Command,
           db: Db, actor: Actor) -> dto.Card:
    return service.mutate(db, actor.id, contract_id, inspection_id, "START", body)


@router.post(ITEM + "/submit")
def submit(contract_id: UUID, inspection_id: UUID, body: dto.Command,
           db: Db, actor: Actor) -> dto.Card:
    return service.mutate(db, actor.id, contract_id, inspection_id, "SUBMIT", body)


@router.post(ITEM + "/retake")
def retake(contract_id: UUID, inspection_id: UUID, body: dto.Retake,
           db: Db, actor: Actor) -> dto.Card:
    return service.mutate(db, actor.id, contract_id, inspection_id, "RETAKE", body)


@router.post(ITEM + "/complete")
def complete(contract_id: UUID, inspection_id: UUID, body: dto.Complete,
           db: Db, actor: Actor) -> dto.Card:
    return service.mutate(db, actor.id, contract_id, inspection_id, "COMPLETE", body)


@router.post(ITEM + "/cancel")
def cancel(contract_id: UUID, inspection_id: UUID, body: dto.Cancel,
           db: Db, actor: Actor) -> dto.Card:
    return service.mutate(db, actor.id, contract_id, inspection_id, "CANCEL", body)


def _form():
    schema = dto.Capture.model_json_schema()
    schema.pop("$defs", None)
    schema["properties"]["file"] = {"type": "string", "format": "binary"}
    schema["required"].append("file")
    return {
        "requestBody": {"required": True, "content": {"multipart/form-data": {"schema": schema}}},
    }


@router.post(
    TASK + "/photos", status_code=201, openapi_extra=_form(),
    responses={n: {"model": InventoryApiError} for n in (413, 415, 429)},
)
async def upload(contract_id: UUID, inspection_id: UUID, task_id: UUID, request: Request,
                 actor: Actor,
                 db: Db, settings: Settings, storage: StorageFactory) -> dto.UploadResult:
    actor_id = actor.id
    target = await run_in_threadpool(
        evidence.read_target, db, actor_id, contract_id, inspection_id, task_id,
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
                dto.Capture, {},
            )
            command = evidence.InspectionUpload(actor_id, target, inspection_id, task_id, fields)
            return await run_in_threadpool(
                media.upload, db, command, file, mime, settings, config, storage,
            )
    finally:
        slots.release()


@router.get(
    "/inspection-media/{media_id}/content", response_class=Response,
    responses={200: {"content": {
        mime: {"schema": {"type": "string", "format": "binary"}} for mime in EXTENSIONS
    }}},
)
def content(media_id: UUID, db: Db, actor: Actor, storage: StorageFactory) -> Response:
    try:
        row = db.execute(
            select(InspectionPhoto, Inspection.contract_id)
            .join(Inspection, Inspection.id == InspectionPhoto.inspection_id)
            .where(InspectionPhoto.id == media_id),
        ).one_or_none()
        if not row:
            raise NotFoundError()
        photo, contract = row
        obj = repository.get(db, actor.id, contract, photo.inspection_id)
        photo = db.get(InspectionPhoto, media_id, populate_existing=True)
        if not photo or (not photo.sealed_at and actor.id != obj.assigned_to_user_id):
            raise NotFoundError()
        key, size = photo.storage_key, photo.size_bytes
        mime, digest = photo.content_type, photo.sha256
    finally:
        db.rollback()
    return open_photo_content(storage, media_id=media_id, key=key, size=size, mime=mime,
                              digest=digest)
