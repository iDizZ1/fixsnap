from dataclasses import dataclass
from datetime import datetime, timedelta

from sqlalchemy import delete, func
from sqlalchemy.orm import Session

from app.modules.auth.config import AuthSettings
from app.modules.auth.models import AuthChallenge, AuthRateLimit, AuthSession


@dataclass(frozen=True)
class CleanupCounts:
    challenges: int
    sessions: int
    rate_limits: int


def cleanup_expired_auth_data(
    db: Session, settings: AuthSettings, *, now: datetime,
) -> CleanupCounts:
    """Удаляет старые записи авторизации и фиксирует транзакцию."""
    challenge_cutoff = now - timedelta(days=settings.challenge_retention_days)
    cooldown_cutoff = now - timedelta(seconds=settings.otp_resend_seconds)
    challenges = db.execute(
        delete(AuthChallenge.__table__).where(
            func.coalesce(
                AuthChallenge.consumed_at, AuthChallenge.invalidated_at, AuthChallenge.expires_at,
            ) <= challenge_cutoff,
            AuthChallenge.created_at <= cooldown_cutoff,
        ),
    ).rowcount
    sessions = db.execute(
        delete(AuthSession.__table__).where(
            AuthSession.expires_at <= now - timedelta(days=settings.session_retention_days),
        ),
    ).rowcount
    limits = db.execute(
        delete(AuthRateLimit.__table__).where(
            AuthRateLimit.window_end <= now - timedelta(days=settings.rate_limit_retention_days),
        ),
    ).rowcount
    db.commit()
    return CleanupCounts(challenges, sessions, limits)
