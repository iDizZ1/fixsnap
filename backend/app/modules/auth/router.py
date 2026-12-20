from ipaddress import IPv6Address, ip_address
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.integrations.otp.base import OtpProvider
from app.integrations.otp.demo import DemoOtpProvider
from app.integrations.otp.fake import FakeOtpProvider
from app.modules.auth.config import AuthSettings
from app.modules.auth.dependencies import (
    AuthContext,
    get_auth_context,
    get_configured_auth_settings,
)
from app.modules.auth.enums import DeliveryChannel
from app.modules.auth.errors import AuthError
from app.modules.auth.http import AuthRoute
from app.modules.auth.schemas import (
    ChallengeRequest,
    ChallengeResponse,
    RefreshRequest,
    TokenResponse,
    VerifyRequest,
    VerifyResponse,
)
from app.modules.auth.service import (
    ChallengeIssued,
    VerifiedLogin,
    request_login_code,
    resend_login_code,
    verify_login_code,
)
from app.modules.auth.sessions import TokenPair, refresh_session, revoke_session
from app.modules.users.schemas import Profile

router = APIRouter(prefix="/auth", tags=["auth"], route_class=AuthRoute)
ConfiguredAuth = Annotated[AuthSettings, Depends(get_configured_auth_settings)]
Database = Annotated[Session, Depends(get_db)]


def get_otp_provider(settings: ConfiguredAuth) -> OtpProvider:
    if settings.otp_provider == "fake":
        return FakeOtpProvider()
    if settings.otp_provider == "demo":
        return DemoOtpProvider(settings)
    raise AuthError("SERVICE_UNAVAILABLE")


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


@router.post("/sms/challenges", status_code=201, response_model=ChallengeResponse)
def issue_challenge(
    body: ChallengeRequest, request: Request, settings: ConfiguredAuth,
    provider: Annotated[OtpProvider, Depends(get_otp_provider)], db: Database,
) -> ChallengeIssued:
    return request_login_code(
        db, settings, provider, phone=body.phone,
        channel=DeliveryChannel.SMS, client_ip=_client_ip(request),
    )


@router.post(
    "/sms/challenges/{challenge_id}/resend", status_code=201, response_model=ChallengeResponse,
)
def resend_challenge(
    challenge_id: UUID, request: Request, settings: ConfiguredAuth,
    provider: Annotated[OtpProvider, Depends(get_otp_provider)], db: Database,
) -> ChallengeIssued:
    return resend_login_code(
        db, settings, provider, challenge_id=challenge_id,
        channel=DeliveryChannel.SMS, client_ip=_client_ip(request),
    )


@router.post("/sms/verify")
def verify_challenge(
    body: VerifyRequest, request: Request, settings: ConfiguredAuth, db: Database,
) -> VerifyResponse:
    login: VerifiedLogin = verify_login_code(
        db, settings, challenge_id=body.challenge_id, code=body.code,
        channel=DeliveryChannel.SMS, client_ip=_client_ip(request),
    )
    tokens = login.tokens
    return VerifyResponse(
        access_token=tokens.access_token,
        refresh_token=tokens.refresh_token,
        expires_in=tokens.expires_in,
        user=Profile.model_validate(login.user),
        is_new_user=login.is_new_user,
    )


@router.post("/refresh", response_model=TokenResponse)
def refresh_tokens(body: RefreshRequest, settings: ConfiguredAuth, db: Database) -> TokenPair:
    return refresh_session(db, settings, body.refresh_token)


@router.post("/logout", status_code=204)
def logout(context: Annotated[AuthContext, Depends(get_auth_context)], db: Database) -> Response:
    revoke_session(db, context.session_id, context.user.id)
    return Response(status_code=204)
