from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.modules.auth.dependencies import get_current_user
from app.modules.properties import service
from app.modules.properties.schemas import (
    PropertyApiError,
    PropertyCreate,
    PropertyCreated,
    PropertyDetails,
    PropertyList,
    PropertyUpdate,
)
from app.modules.users.models import User


def _no_store(response: Response) -> None:
    # Карточки содержат адреса квартир; не сохраняем успешные ответы в HTTP-кешах.
    response.headers["Cache-Control"] = "no-store"


router = APIRouter(
    prefix="/properties",
    tags=["properties"],
    dependencies=[Depends(_no_store)],
    responses={
        401: {"model": PropertyApiError, "description": "Требуется авторизация"},
        422: {"model": PropertyApiError, "description": "Некорректные данные запроса"},
        503: {"model": PropertyApiError, "description": "Сервис временно недоступен"},
    },
)
CurrentUser = Annotated[User, Depends(get_current_user)]
Database = Annotated[Session, Depends(get_db)]
PageLimit = Annotated[int, Query(ge=1, le=100)]
PageOffset = Annotated[int, Query(ge=0, le=2_147_483_647)]
_NOT_FOUND = {"model": PropertyApiError, "description": "Квартира не найдена"}
_FORBIDDEN = {"model": PropertyApiError, "description": "Недостаточно прав на изменение"}


@router.post("", response_model=PropertyCreated, status_code=status.HTTP_201_CREATED)
def create(body: PropertyCreate, actor: CurrentUser, db: Database) -> PropertyCreated:
    return service.create_property_with_contract(db, actor, body)


@router.get("", response_model=PropertyList)
def list_properties(
    actor: CurrentUser, db: Database, limit: PageLimit = 20, offset: PageOffset = 0,
) -> PropertyList:
    return service.list_properties(db, actor, limit=limit, offset=offset)


@router.get("/{property_id}", response_model=PropertyDetails, responses={404: _NOT_FOUND})
def get_property(property_id: UUID, actor: CurrentUser, db: Database) -> PropertyDetails:
    return service.get_property(db, actor, property_id)


@router.patch(
    "/{property_id}", response_model=PropertyDetails, responses={403: _FORBIDDEN, 404: _NOT_FOUND},
)
def patch_property(
    property_id: UUID, body: PropertyUpdate, actor: CurrentUser, db: Database,
) -> PropertyDetails:
    return service.update_property(db, actor, property_id, body)
