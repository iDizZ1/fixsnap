import hmac
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.auth.config import AuthSettings
from app.modules.auth.errors import AuthError
from app.modules.auth.models import AuthSession
from app.modules.auth.security import (
    create_access_token,
    generate_refresh_token,
    hash_refresh_token,
    refresh_session_id,
)
from app.modules.users.models import User


@dataclass(frozen=True)
class TokenPair:
    access_token: str = field(repr=False)
    refresh_token: str = field(repr=False)
    expires_in: int
    token_type: str = "bearer"


def _new_tokens(settings: AuthSettings, session: AuthSession, now: datetime) -> TokenPair:
    access, expires_in = create_access_token(
        settings, session.user_id, session.id, session.expires_at, now,
    )
    if not expires_in:
        raise AuthError("UNAUTHORIZED")
    refresh = generate_refresh_token(session.id)
    session.refresh_token_hash = hash_refresh_token(refresh)
    return TokenPair(access, refresh, expires_in)


def create_session(
    db: Session, settings: AuthSettings, user_id: UUID, *, now: datetime,
) -> TokenPair:
    """Добавляет сессию в транзакцию подтверждения номера."""
    session = AuthSession(
        id=uuid4(),
        user_id=user_id,
        created_at=now,
        expires_at=now + timedelta(seconds=settings.session_ttl_seconds),
        last_used_at=now,
    )
    tokens = _new_tokens(settings, session, now)
    db.add(session)
    return tokens


def get_active_session(
    db: Session, session_id: UUID, user_id: UUID | None = None, *, lock: bool = False,
) -> tuple[AuthSession, User]:
    query = (
        select(AuthSession, User)
        .join(User, User.id == AuthSession.user_id)
        .where(AuthSession.id == session_id, User.deactivated_at.is_(None))
        .execution_options(populate_existing=True)
    )
    if user_id is not None:
        query = query.where(AuthSession.user_id == user_id)
    if lock:
        query = query.with_for_update(of=AuthSession)
    row = db.execute(query).one_or_none()
    if row is None:
        raise AuthError("UNAUTHORIZED")
    session, user = row
    if session.revoked_at is not None or session.expires_at <= datetime.now(UTC):
        raise AuthError("UNAUTHORIZED")
    return session, user


def refresh_session(db: Session, settings: AuthSettings, refresh_token: str) -> TokenPair:
    try:
        session_id = refresh_session_id(refresh_token)
    except ValueError:
        raise AuthError("UNAUTHORIZED") from None
    session, _ = get_active_session(db, session_id, lock=True)
    if not hmac.compare_digest(session.refresh_token_hash, hash_refresh_token(refresh_token)):
        raise AuthError("UNAUTHORIZED")
    now = datetime.now(UTC)
    tokens = _new_tokens(settings, session, now)
    session.last_used_at = max(now, session.last_used_at)
    db.commit()
    return tokens


def revoke_session(db: Session, session_id: UUID, user_id: UUID) -> None:
    session, _ = get_active_session(db, session_id, user_id, lock=True)
    session.revoked_at = datetime.now(UTC)
    db.commit()
