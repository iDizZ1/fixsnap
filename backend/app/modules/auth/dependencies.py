from dataclasses import dataclass
from typing import Annotated
from uuid import UUID

import jwt
from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import ValidationError
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.modules.auth.config import AuthSettings, get_auth_settings
from app.modules.auth.errors import AuthError
from app.modules.auth.security import decode_access_token
from app.modules.auth.sessions import get_active_session
from app.modules.users.models import User

_bearer = HTTPBearer(auto_error=False)


@dataclass(frozen=True)
class AuthContext:
    user: User
    session_id: UUID


def get_configured_auth_settings() -> AuthSettings:
    try:
        return get_auth_settings()
    except ValidationError:
        raise AuthError("SERVICE_UNAVAILABLE") from None


def _get_bearer_token(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
) -> str:
    if credentials is None or len(credentials.credentials) > 4096:
        raise AuthError("UNAUTHORIZED")
    return credentials.credentials


def get_auth_context(
    token: Annotated[str, Depends(_get_bearer_token)],
    settings: Annotated[AuthSettings, Depends(get_configured_auth_settings)],
    db: Annotated[Session, Depends(get_db)],
) -> AuthContext:
    try:
        claims = decode_access_token(settings, token)
    except (jwt.InvalidTokenError, TypeError, OverflowError):
        raise AuthError("UNAUTHORIZED") from None
    session, user = get_active_session(db, claims.session_id, claims.user_id)
    return AuthContext(user=user, session_id=session.id)


def get_current_user(context: Annotated[AuthContext, Depends(get_auth_context)]) -> User:
    return context.user
