"""HTTP API исходной описи; все операции требуют договорного доступа."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.modules.auth.dependencies import get_current_user
from app.modules.inventory import service
from app.modules.inventory.schemas import (
    MAX_REVISION,
    InventoryApiError,
    InventoryDetails,
    ItemCreate,
    ItemResult,
    ItemUpdate,
    OrderUpdate,
    RevisionResult,
    RoomCreate,
    RoomResult,
    RoomUpdate,
)
from app.modules.users.models import User


def _no_store(response: Response) -> None:
    response.headers["Cache-Control"] = "no-store"


router = APIRouter(
    prefix="/contracts/{contract_id}/inventory",
    tags=["inventory"],
    dependencies=[Depends(_no_store)],
    responses={
        401: {"model": InventoryApiError, "description": "Требуется авторизация"},
        403: {"model": InventoryApiError, "description": "Недостаточно прав"},
        404: {"model": InventoryApiError, "description": "Объект не найден"},
        422: {"model": InventoryApiError, "description": "Некорректные данные запроса"},
        503: {"model": InventoryApiError, "description": "Сервис временно недоступен"},
    },
)
CurrentUser = Annotated[User, Depends(get_current_user)]
Database = Annotated[Session, Depends(get_db)]
ExpectedRevision = Annotated[int, Query(ge=1, le=MAX_REVISION)]
_CONFLICT = {
    409: {
        "model": InventoryApiError, "description": "Устаревшая ревизия или недопустимое состояние",
    },
}

_DELETE_CONFLICT = {
    409: {
        "model": InventoryApiError,
        "description": "Устаревшая ревизия, недопустимое состояние или MEDIA_TARGET_HAS_PHOTOS",
    },
}


@router.get("", response_model=InventoryDetails)
def get_inventory(contract_id: UUID, actor: CurrentUser, db: Database) -> InventoryDetails:
    return service.get_inventory(db, actor, contract_id)


@router.post(
    "/rooms", response_model=RoomResult, status_code=status.HTTP_201_CREATED,
    responses=_CONFLICT,
)
def add_room(
    contract_id: UUID, body: RoomCreate, actor: CurrentUser, db: Database,
) -> RoomResult:
    return service.add_room(db, actor, contract_id, body)


# Статический путь регистрируется до динамического пути с room_id.
@router.put("/rooms/order", response_model=RevisionResult, responses=_CONFLICT)
def reorder_rooms(
    contract_id: UUID, body: OrderUpdate, actor: CurrentUser, db: Database,
) -> RevisionResult:
    return service.reorder_rooms(db, actor, contract_id, body)


@router.get("/rooms/{room_id}", response_model=RoomResult)
def get_room(contract_id: UUID, room_id: UUID, actor: CurrentUser, db: Database) -> RoomResult:
    return service.get_room(db, actor, contract_id, room_id)


@router.patch("/rooms/{room_id}", response_model=RoomResult, responses=_CONFLICT)
def update_room(
    contract_id: UUID, room_id: UUID, body: RoomUpdate, actor: CurrentUser, db: Database,
) -> RoomResult:
    return service.update_room(db, actor, contract_id, room_id, body)


@router.delete("/rooms/{room_id}", response_model=RevisionResult, responses=_DELETE_CONFLICT)
def delete_room(
    contract_id: UUID, room_id: UUID, expected_revision: ExpectedRevision,
    actor: CurrentUser, db: Database,
) -> RevisionResult:
    return service.delete_draft_room(db, actor, contract_id, room_id, expected_revision)


@router.post(
    "/rooms/{room_id}/items", response_model=ItemResult, status_code=status.HTTP_201_CREATED,
    responses=_CONFLICT,
)
def add_item(
    contract_id: UUID, room_id: UUID, body: ItemCreate, actor: CurrentUser, db: Database,
) -> ItemResult:
    return service.add_item(db, actor, contract_id, room_id, body)


@router.put("/rooms/{room_id}/items/order", response_model=RevisionResult, responses=_CONFLICT)
def reorder_room_items(
    contract_id: UUID, room_id: UUID, body: OrderUpdate, actor: CurrentUser, db: Database,
) -> RevisionResult:
    return service.reorder_room_items(db, actor, contract_id, room_id, body)


@router.get("/items/{item_id}", response_model=ItemResult)
def get_item(contract_id: UUID, item_id: UUID, actor: CurrentUser, db: Database) -> ItemResult:
    return service.get_item(db, actor, contract_id, item_id)


@router.patch("/items/{item_id}", response_model=ItemResult, responses=_CONFLICT)
def update_item(
    contract_id: UUID, item_id: UUID, body: ItemUpdate, actor: CurrentUser, db: Database,
) -> ItemResult:
    return service.update_item(db, actor, contract_id, item_id, body)


@router.delete("/items/{item_id}", response_model=RevisionResult, responses=_DELETE_CONFLICT)
def delete_item(
    contract_id: UUID, item_id: UUID, expected_revision: ExpectedRevision,
    actor: CurrentUser, db: Database,
) -> RevisionResult:
    return service.delete_draft_item(db, actor, contract_id, item_id, expected_revision)
