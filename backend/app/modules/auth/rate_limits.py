import hmac
from datetime import UTC, datetime, timedelta
from math import ceil

from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.modules.auth.enums import RateLimitScope
from app.modules.auth.errors import AuthError
from app.modules.auth.models import AuthRateLimit


def consume_rate_limit(
    db: Session,
    *,
    scope: RateLimitScope,
    subject: str,
    secret: bytes,
    limit: int,
    window_seconds: int,
    now: datetime,
) -> None:
    start_seconds = int(now.timestamp()) // window_seconds * window_seconds
    start = datetime.fromtimestamp(start_seconds, UTC)
    end = start + timedelta(seconds=window_seconds)
    subject_hmac = hmac.digest(secret, f"{scope}:{subject}".encode(), "sha256")
    statement = (
        insert(AuthRateLimit)
        .values(
            scope=scope,
            subject_hmac=subject_hmac,
            window_start=start,
            window_end=end,
            requests_count=1,
        )
        .on_conflict_do_update(
            index_elements=[
                AuthRateLimit.scope, AuthRateLimit.subject_hmac, AuthRateLimit.window_start,
            ],
            set_={"requests_count": AuthRateLimit.requests_count + 1},
            where=AuthRateLimit.requests_count < limit,
        )
        .returning(AuthRateLimit.requests_count)
    )
    if db.scalar(statement) is None:
        raise AuthError("RATE_LIMITED", retry_after=max(1, ceil((end - now).total_seconds())))
