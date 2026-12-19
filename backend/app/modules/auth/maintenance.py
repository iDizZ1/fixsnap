from dataclasses import dataclass
from datetime import datetime, timedelta

from sqlalchemy import and_, func
from sqlalchemy.orm import Session

from app.db.maintenance import delete_batch
from app.modules.auth.config import AuthMaintenanceSettings
from app.modules.auth.models import AuthChallenge, AuthRateLimit, AuthSession


@dataclass(frozen=True)
class CleanupCounts:
    challenges: int
    sessions: int
    rate_limits: int


def expired_records(settings: AuthMaintenanceSettings, now: datetime):
    challenge_cutoff = now - timedelta(days=settings.challenge_retention_days)
    cooldown_cutoff = now - timedelta(seconds=settings.otp_resend_seconds)
    return {
        "challenges": (AuthChallenge.__table__, and_(
            func.coalesce(
                AuthChallenge.consumed_at, AuthChallenge.invalidated_at, AuthChallenge.expires_at,
            ) <= challenge_cutoff,
            AuthChallenge.created_at <= cooldown_cutoff,
        )),
        "sessions": (AuthSession.__table__, AuthSession.expires_at <= (
            now - timedelta(days=settings.session_retention_days)
        )),
        "rate_limits": (AuthRateLimit.__table__, AuthRateLimit.window_end <= (
            now - timedelta(days=settings.rate_limit_retention_days)
        )),
    }


def cleanup_expired_auth_data(
    db: Session, settings: AuthMaintenanceSettings, *, now: datetime, limit: int | None = None,
) -> CleanupCounts:
    """Удаляет старые записи авторизации и фиксирует транзакцию."""
    counts = {
        name: delete_batch(db, table, condition, limit)
        for name, (table, condition) in expired_records(settings, now).items()
    }
    db.commit()
    return CleanupCounts(**counts)
