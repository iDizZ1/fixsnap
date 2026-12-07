from ipaddress import IPv6Address, ip_address
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request, Response
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.modules.auth.dependencies import get_current_user
from app.modules.invitations import service
from app.modules.invitations.config import InvitationSettings, get_invitation_settings
from app.modules.invitations.schemas import (
    InvitationAccepted,
    InvitationApiError,
    InvitationCreate,
    InvitationCredentials,
    InvitationDetails,
    InvitationIssued,
    InvitationList,
    InvitationPreview,
)
from app.modules.users.models import User

router = APIRouter(tags=["invitations"])
CurrentUser = Annotated[User, Depends(get_current_user)]
Database = Annotated[Session, Depends(get_db)]
Settings = Annotated[InvitationSettings, Depends(get_invitation_settings)]
CONTRACT_INVITATIONS = "/contracts/{contract_id}/invitations"
INVITATION_DETAILS = CONTRACT_INVITATIONS + "/{invitation_id}"

_ERRORS = {
    401: "Требуется действующий токен (UNAUTHORIZED)",
    403: "Недостаточно прав или аккаунт неактивен",
    404: "Объект не найден (NOT_FOUND) или приглашение недействительно (INVALID_INVITATION)",
    409: "Текущий статус, действующее приглашение или существующее участие мешают операции",
    410: "Срок приглашения истёк (INVITATION_EXPIRED)",
    422: "Некорректные данные (VALIDATION_ERROR)",
    429: "Превышен лимит (RATE_LIMITED)",
    503: "Конфигурация или БД недоступны (SERVICE_UNAVAILABLE)",
}
_HEADERS = {401: "WWW-Authenticate", 429: "Retry-After"}
_ISSUED_RESPONSE = {
    "headers": {"Cache-Control": {"schema": {"type": "string", "const": "no-store"}}},
}


def _document_errors(*codes: int) -> dict:
    responses = {
        status: {"model": InvitationApiError, "description": _ERRORS[status]}
        for status in sorted({401, 403, 404, 422, 503, *codes})
    }
    for status in responses.keys() & _HEADERS.keys():
        responses[status]["headers"] = {
            _HEADERS[status]: {"schema": {"type": "string"}},
        }
    return responses


def _client_ip(request: Request) -> str:
    if request.client is None:
        return "unknown"
    try:
        ip = ip_address(request.client.host)
    except ValueError:
        return "unknown"
    if isinstance(ip, IPv6Address) and ip.ipv4_mapped is not None:
        return str(ip.ipv4_mapped)
    return str(ip)


@router.post(
    CONTRACT_INVITATIONS, status_code=201, response_model=InvitationIssued,
    responses={**_document_errors(409, 429), 201: _ISSUED_RESPONSE},
)
def issue(
    contract_id: UUID, body: InvitationCreate, response: Response, actor: CurrentUser, db: Database,
    settings: Settings,
) -> InvitationIssued:
    response.headers["Cache-Control"] = "no-store"
    return service.issue_invitation(
        db, settings, actor, contract_id, recipient_phone=body.recipient_phone,
    )


@router.get(
    CONTRACT_INVITATIONS, response_model=InvitationList, responses=_document_errors(),
)
def list_invitations(
    contract_id: UUID, actor: CurrentUser, db: Database,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> InvitationList:
    return service.list_invitations(db, actor, contract_id, limit, offset)


@router.get(
    INVITATION_DETAILS, response_model=InvitationDetails, responses=_document_errors(),
)
def details(
    contract_id: UUID, invitation_id: UUID, actor: CurrentUser, db: Database,
) -> InvitationDetails:
    return service.get_details(db, actor, contract_id, invitation_id)


@router.post(
    INVITATION_DETAILS + "/resend", status_code=201, response_model=InvitationIssued,
    responses={**_document_errors(409, 429), 201: _ISSUED_RESPONSE},
)
def resend(
    contract_id: UUID, invitation_id: UUID, response: Response, actor: CurrentUser, db: Database,
    settings: Settings,
) -> InvitationIssued:
    response.headers["Cache-Control"] = "no-store"
    return service.issue_invitation(db, settings, actor, contract_id, previous_id=invitation_id)


@router.post(
    INVITATION_DETAILS + "/revoke", response_model=InvitationDetails,
    responses=_document_errors(409, 410),
)
def revoke(
    contract_id: UUID, invitation_id: UUID, actor: CurrentUser, db: Database,
) -> InvitationDetails:
    return service.revoke(db, actor, contract_id, invitation_id)


@router.post(
    "/invitations/preview", response_model=InvitationPreview,
    responses=_document_errors(409, 410, 429),
)
def preview(
    body: InvitationCredentials, request: Request, actor: CurrentUser, db: Database,
    settings: Settings,
) -> InvitationPreview:
    return service.preview(db, settings, actor, body, _client_ip(request))


@router.post(
    "/invitations/accept", response_model=InvitationAccepted,
    responses=_document_errors(409, 410, 429),
)
def accept(
    body: InvitationCredentials, request: Request, actor: CurrentUser, db: Database,
    settings: Settings,
) -> InvitationAccepted:
    return service.accept(db, settings, actor, body, _client_ip(request))
