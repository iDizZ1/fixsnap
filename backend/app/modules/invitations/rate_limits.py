from datetime import UTC, datetime, timedelta
from math import ceil

from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.engine import Connection
from sqlalchemy.orm import Session

from app.core.exceptions import RateLimitedError
from app.db.maintenance import delete_batch
from app.modules.invitations.config import InvitationMaintenanceSettings, InvitationSettings
from app.modules.invitations.enums import InvitationRateScope as Scope
from app.modules.invitations.models import InvitationRateLimit
from app.modules.invitations.security import hash_subject

RateRule = tuple[Scope, str, int]


def consume_rate_limits(
    db: Session,
    settings: InvitationSettings,
    rules: tuple[RateRule, ...],
    window_seconds: int,
    now: datetime,
) -> None:
    start_seconds = int(now.timestamp()) // window_seconds * window_seconds
    start = datetime.fromtimestamp(start_seconds, UTC)
    end = start + timedelta(seconds=window_seconds)
    bind = db.get_bind()
    engine = bind.engine if isinstance(bind, Connection) else bind
    blocked = False
    # Счётчики остаются зафиксированными при откате операции с договором.
    with Session(engine) as counter_db, counter_db.begin():
        for scope, subject, limit in rules:
            statement = (
                insert(InvitationRateLimit)
                .values(
                    scope=scope,
                    subject_hmac=hash_subject(settings, scope, subject),
                    window_start=start,
                    window_end=end,
                    requests_count=1,
                )
                .on_conflict_do_update(
                    index_elements=["scope", "subject_hmac", "window_start"],
                    set_={"requests_count": InvitationRateLimit.requests_count + 1},
                    where=InvitationRateLimit.requests_count < limit,
                )
                .returning(InvitationRateLimit.requests_count)
            )
            if counter_db.scalar(statement) is None:
                blocked = True
    if blocked:
        raise RateLimitedError(ceil((end - now).total_seconds()))


def expired_rate_limits(settings: InvitationMaintenanceSettings, now: datetime):
    cutoff = now - timedelta(days=settings.rate_limit_retention_days)
    return InvitationRateLimit.window_end <= cutoff


def purge_rate_limits(
    db: Session, settings: InvitationMaintenanceSettings, now: datetime, *,
    limit: int | None = None,
) -> int:
    condition = expired_rate_limits(settings, now)
    return delete_batch(db, InvitationRateLimit.__table__, condition, limit)
