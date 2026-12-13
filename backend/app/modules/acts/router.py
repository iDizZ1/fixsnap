"""HTTP API редакций акта и отдельного подтверждения подписи."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.integrations.otp.base import OtpProvider
from app.modules.acts import challenges, schemas, service, signing
from app.modules.auth.config import AuthSettings
from app.modules.auth.dependencies import get_configured_auth_settings, get_current_user
from app.modules.auth.router import _client_ip, get_otp_provider
from app.modules.users.models import User

router = APIRouter(
    prefix="/contracts/{contract_id}/acts", tags=["Acts"],
    responses={
        401: {"model": schemas.ApiError, "description": "Требуется авторизация"},
        403: {"model": schemas.ApiError, "description": "Недостаточно прав"},
        404: {"model": schemas.ApiError, "description": "Объект не найден"},
        409: {"model": schemas.ApiError, "description": "Конфликт редакции или состояния"},
        422: {"model": schemas.ApiError, "description": "Некорректные данные или код"},
        429: {"model": schemas.ApiError, "description": "Превышен лимит запросов"},
        503: {"model": schemas.ApiError, "description": "Сервис временно недоступен"},
    },
)
Db = Annotated[Session, Depends(get_db)]
Actor = Annotated[User, Depends(get_current_user)]
Settings = Annotated[AuthSettings, Depends(get_configured_auth_settings)]
Provider = Annotated[OtpProvider, Depends(get_otp_provider)]
Limit = Annotated[int, Query(ge=1, le=100)]
Offset = Annotated[int, Query(ge=0, le=2_147_483_647)]


@router.get("")
def list_acts(
    contract_id: UUID, db: Db, actor: Actor, limit: Limit = 20, offset: Offset = 0,
) -> schemas.ActList:
    return service.list_acts(db, actor.id, contract_id, limit, offset)


@router.post("/move-in/prepare")
def prepare_move_in(
    contract_id: UUID, body: schemas.PrepareCommand, db: Db, actor: Actor,
) -> schemas.ActMutationResult:
    return service.prepare_move_in(db, actor.id, contract_id, body)


@router.get("/{revision_id}")
def get_act(
    contract_id: UUID, revision_id: UUID, db: Db, actor: Actor,
) -> schemas.ActRevisionDetails:
    return service.get_act(db, actor.id, contract_id, revision_id)


@router.post("/{revision_id}/signature-challenges", status_code=201)
def issue_signature_code(
    contract_id: UUID, revision_id: UUID, body: schemas.RevisionCommand, request: Request,
    db: Db, actor: Actor, settings: Settings, provider: Provider,
) -> schemas.SignatureChallengeIssued:
    return challenges.request_signature_code(
        db, actor.id, contract_id, revision_id, body, settings, provider, _client_ip(request),
    )


@router.post("/{revision_id}/sign")
def sign_act(
    contract_id: UUID, revision_id: UUID, body: schemas.SignCommand, request: Request,
    db: Db, actor: Actor, settings: Settings,
) -> schemas.ActMutationResult:
    return signing.sign_act(db, actor.id, contract_id, revision_id, body, settings,
                            _client_ip(request))


@router.post("/{revision_id}/revoke-signature")
def revoke_signature(
    contract_id: UUID, revision_id: UUID, body: schemas.RevisionCommand, db: Db, actor: Actor,
) -> schemas.ActMutationResult:
    return signing.revoke_first_signature(db, actor.id, contract_id, revision_id, body)
