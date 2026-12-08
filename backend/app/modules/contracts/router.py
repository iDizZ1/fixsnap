"""HTTP API договоров с общей авторизацией и обработкой ошибок."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.modules.auth.dependencies import get_current_user
from app.modules.contracts import service
from app.modules.contracts.enums import ContractRole, ContractStatus
from app.modules.contracts.schemas import (
    ContractApiError,
    ContractCreate,
    ContractCreated,
    ContractDetails,
    ContractList,
    ContractUpdate,
    ParticipantList,
)
from app.modules.users.models import User


def _no_store(response: Response) -> None:
    # Условия аренды, адреса и данные участников не должны сохраняться в HTTP-кешах.
    response.headers["Cache-Control"] = "no-store"


router = APIRouter(
    tags=["contracts"],
    dependencies=[Depends(_no_store)],
    responses={
        401: {"model": ContractApiError, "description": "Требуется авторизация"},
        422: {"model": ContractApiError, "description": "Некорректные данные запроса"},
        503: {"model": ContractApiError, "description": "Сервис временно недоступен"},
    },
)
CurrentUser = Annotated[User, Depends(get_current_user)]
Database = Annotated[Session, Depends(get_db)]
PageLimit = Annotated[int, Query(ge=1, le=100)]
PageOffset = Annotated[int, Query(ge=0, le=2_147_483_647)]
_NOT_FOUND = {"model": ContractApiError, "description": "Объект не найден"}
_FORBIDDEN = {"model": ContractApiError, "description": "Недостаточно прав"}
_CONFLICT = {"model": ContractApiError, "description": "Недопустимое состояние договора"}


@router.post(
    "/properties/{property_id}/contracts",
    response_model=ContractCreated,
    status_code=status.HTTP_201_CREATED,
    responses={403: _FORBIDDEN, 404: _NOT_FOUND},
)
def create_contract(
    property_id: UUID, body: ContractCreate, actor: CurrentUser, db: Database,
) -> ContractCreated:
    return service.create_contract_draft(db, actor, property_id, body)


@router.get("/contracts", response_model=ContractList)
def list_contracts(
    actor: CurrentUser, db: Database, role: ContractRole | None = None,
    status: ContractStatus | None = None, property_id: UUID | None = None,
    limit: PageLimit = 20, offset: PageOffset = 0,
) -> ContractList:
    return service.list_my_contracts(
        db, actor, role=role, status=status, property_id=property_id, limit=limit, offset=offset,
    )


@router.get("/contracts/{contract_id}", response_model=ContractDetails, responses={404: _NOT_FOUND})
def get_contract(contract_id: UUID, actor: CurrentUser, db: Database) -> ContractDetails:
    return service.get_contract(db, actor, contract_id)


@router.patch(
    "/contracts/{contract_id}", response_model=ContractDetails,
    responses={403: _FORBIDDEN, 404: _NOT_FOUND, 409: _CONFLICT},
)
def patch_contract(
    contract_id: UUID, body: ContractUpdate, actor: CurrentUser, db: Database,
) -> ContractDetails:
    return service.update_contract_terms(db, actor, contract_id, body)


@router.get(
    "/contracts/{contract_id}/participants", response_model=ParticipantList,
    responses={404: _NOT_FOUND},
)
def list_participants(contract_id: UUID, actor: CurrentUser, db: Database) -> ParticipantList:
    return service.get_contract_participants(db, actor, contract_id)


@router.post(
    "/contracts/{contract_id}/cancel", response_model=ContractDetails,
    responses={403: _FORBIDDEN, 404: _NOT_FOUND, 409: _CONFLICT},
)
def cancel_contract(contract_id: UUID, actor: CurrentUser, db: Database) -> ContractDetails:
    return service.cancel_contract_draft(db, actor, contract_id)
