import hashlib
import hmac
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from math import ceil
from uuid import UUID, uuid4

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.integrations.otp.base import DeliveryOutcome, DeliveryResult, OtpProvider
from app.modules.auth.config import AuthSettings
from app.modules.auth.enums import ChallengePurpose, DeliveryChannel, DeliveryStatus, RateLimitScope
from app.modules.auth.errors import AuthError
from app.modules.auth.models import AuthChallenge
from app.modules.auth.otp_codes import select_otp_code, validate_demo_recipient
from app.modules.auth.rate_limits import consume_rate_limit
from app.modules.auth.security import generate_otp, make_code_hmac, normalize_phone
from app.modules.auth.sessions import TokenPair, create_session
from app.modules.users.models import User
from app.modules.users.service import get_or_create_verified_user


@dataclass(frozen=True)
class ChallengeIssued:
    challenge_id: UUID
    expires_in: int
    resend_after: int


def request_login_code(
    db: Session,
    settings: AuthSettings,
    provider: OtpProvider,
    *,
    phone: str,
    channel: DeliveryChannel,
    client_ip: str,
) -> ChallengeIssued:
    try:
        normalized_phone = normalize_phone(phone)
    except ValueError:
        raise AuthError("VALIDATION_ERROR") from None
    return _issue_login_code(db, settings, provider, channel, client_ip, phone=normalized_phone)


def resend_login_code(
    db: Session,
    settings: AuthSettings,
    provider: OtpProvider,
    *,
    challenge_id: UUID,
    channel: DeliveryChannel,
    client_ip: str,
) -> ChallengeIssued:
    return _issue_login_code(db, settings, provider, channel, client_ip, resend_id=challenge_id)


def _issue_login_code(
    db: Session,
    settings: AuthSettings,
    provider: OtpProvider,
    channel: DeliveryChannel,
    client_ip: str,
    *,
    phone: str | None = None,
    resend_id: UUID | None = None,
) -> ChallengeIssued:
    purpose = ChallengePurpose.LOGIN
    now = datetime.now(UTC)
    secret = settings.rate_limit_secret.get_secret_value().encode()
    try:
        consume_rate_limit(
            db, scope=RateLimitScope.SEND_IP, subject=client_ip, secret=secret,
            limit=settings.send_ip_limit, window_seconds=settings.send_window_seconds, now=now,
        )
        if resend_id is not None:
            phone = db.scalar(select(AuthChallenge.phone_e164).where(
                AuthChallenge.id == resend_id,
                AuthChallenge.channel == channel,
                AuthChallenge.purpose == purpose,
            ))
        if phone is None:
            raise AuthError("INVALID_CODE")
        consume_rate_limit(
            db, scope=RateLimitScope.SEND_PHONE, subject=phone, secret=secret,
            limit=settings.send_phone_limit, window_seconds=settings.send_window_seconds, now=now,
        )
        validate_demo_recipient(settings, phone)
        lock_key = hashlib.sha256(f"{purpose}:{phone}".encode()).digest()[:8]
        db.execute(select(func.pg_advisory_xact_lock(int.from_bytes(lock_key, "big", signed=True))))
        previous = db.scalar(
            select(AuthChallenge)
            .where(AuthChallenge.phone_e164 == phone, AuthChallenge.purpose == purpose)
            .order_by(AuthChallenge.created_at.desc(), AuthChallenge.id.desc())
            .limit(1)
            .with_for_update()
            .execution_options(populate_existing=True),
        )
        now = datetime.now(UTC)
        if resend_id is not None and (
            previous is None or previous.id != resend_id or previous.consumed_at is not None
        ):
            raise AuthError("INVALID_STATE")

        cooldown = timedelta(seconds=settings.otp_resend_seconds)
        if previous is not None:
            remaining = (previous.created_at + cooldown - now).total_seconds()
            if remaining > 0:
                raise AuthError("RATE_LIMITED", retry_after=ceil(remaining))

        otp_key = settings.otp_hmac_secret.get_secret_value().encode()
        challenge_id = uuid4()
        code = select_otp_code(
            settings, "login", generate_otp,
            lambda candidate: previous is not None and hmac.compare_digest(
                previous.code_hmac,
                make_code_hmac(otp_key, previous.id, phone, purpose, previous.channel, candidate),
            ),
        )
        if (
            previous is not None and previous.consumed_at is None
            and previous.invalidated_at is None
        ):
            previous.invalidated_at = now
            db.flush()
        expires_at = now + timedelta(seconds=settings.otp_ttl_seconds)
        db.add(AuthChallenge(
            id=challenge_id,
            phone_e164=phone,
            purpose=purpose,
            channel=channel,
            provider=provider.name,
            code_hmac=make_code_hmac(
                otp_key, challenge_id, phone, purpose, channel, code,
            ),
            created_at=now,
            expires_at=expires_at,
            max_attempts=settings.otp_max_attempts,
        ))
    except AuthError:
        # Учитываем запросы, отклонённые последующей проверкой или cooldown.
        db.commit()
        raise
    db.commit()

    ttl = max(0, ceil((expires_at - datetime.now(UTC)).total_seconds()))
    result = DeliveryResult(DeliveryOutcome.UNKNOWN)
    if ttl:
        try:
            result = provider.send_code(
                phone, code, ttl_seconds=ttl, timeout_seconds=settings.otp_timeout_seconds,
            )
        except (TimeoutError, OSError):
            pass

    _finish_delivery(db, challenge_id, result)
    finished_at = datetime.now(UTC)
    return ChallengeIssued(
        challenge_id,
        max(0, ceil((expires_at - finished_at).total_seconds())),
        max(0, ceil((now + cooldown - finished_at).total_seconds())),
    )


def _finish_delivery(db: Session, challenge_id: UUID, result: DeliveryResult) -> None:
    challenge = db.get(AuthChallenge, challenge_id, with_for_update=True, populate_existing=True)
    now = datetime.now(UTC)
    if (
        challenge is None
        or challenge.delivery_status != DeliveryStatus.PENDING
        or challenge.expires_at <= now
        or challenge.invalidated_at is not None
        or challenge.consumed_at is not None
    ):
        db.rollback()
        raise AuthError("SERVICE_UNAVAILABLE")

    challenge.delivery_status = {
        DeliveryOutcome.ACCEPTED: DeliveryStatus.SENT,
        DeliveryOutcome.REJECTED: DeliveryStatus.FAILED,
        DeliveryOutcome.UNKNOWN: DeliveryStatus.UNKNOWN,
    }[result.outcome]
    challenge.provider_request_id = result.provider_request_id
    if result.outcome == DeliveryOutcome.ACCEPTED:
        challenge.last_sent_at = now
    db.commit()
    if result.outcome != DeliveryOutcome.ACCEPTED:
        raise AuthError("SERVICE_UNAVAILABLE")


@dataclass(frozen=True)
class VerifiedLogin:
    tokens: TokenPair
    user: User
    is_new_user: bool


def verify_login_code(
    db: Session,
    settings: AuthSettings,
    *,
    challenge_id: UUID,
    code: str,
    channel: DeliveryChannel,
    client_ip: str,
) -> VerifiedLogin:
    secret = settings.rate_limit_secret.get_secret_value().encode()
    now = datetime.now(UTC)
    try:
        consume_rate_limit(
            db, scope=RateLimitScope.VERIFY_IP, subject=client_ip, secret=secret,
            limit=settings.verify_ip_limit, window_seconds=settings.verify_window_seconds, now=now,
        )
        phone = db.scalar(select(AuthChallenge.phone_e164).where(AuthChallenge.id == challenge_id))
        if phone is None:
            raise AuthError("INVALID_CODE")
        consume_rate_limit(
            db, scope=RateLimitScope.VERIFY_PHONE, subject=phone, secret=secret,
            limit=settings.verify_phone_limit,
            window_seconds=settings.verify_window_seconds, now=now,
        )

        validate_demo_recipient(settings, phone)
        challenge = db.get(
            AuthChallenge, challenge_id, with_for_update=True, populate_existing=True,
        )
        now = datetime.now(UTC)
        if (
            challenge is None
            or challenge.purpose != ChallengePurpose.LOGIN
            or (challenge.provider == "demo" and settings.otp_provider != "demo")
            or challenge.channel != channel
            or challenge.delivery_status != DeliveryStatus.SENT
            or challenge.expires_at <= now
            or challenge.consumed_at is not None
            or challenge.invalidated_at is not None
            or challenge.attempts_used >= challenge.max_attempts
        ):
            raise AuthError("INVALID_CODE")

        expected = make_code_hmac(
            settings.otp_hmac_secret.get_secret_value().encode(),
            challenge.id, challenge.phone_e164, challenge.purpose, challenge.channel, code,
        )
        if not hmac.compare_digest(challenge.code_hmac, expected):
            challenge.attempts_used += 1
            if challenge.attempts_used == challenge.max_attempts:
                challenge.invalidated_at = now
            raise AuthError("INVALID_CODE")
    except AuthError:
        # Проверки и попытки сохраняются при отказе во входе.
        db.commit()
        raise

    user, is_new_user = get_or_create_verified_user(db, challenge.phone_e164, now)
    challenge.consumed_at = now
    if user.deactivated_at is not None:
        db.commit()
        raise AuthError("ACCOUNT_INACTIVE")
    tokens = create_session(db, settings, user.id, now=now)
    db.commit()
    return VerifiedLogin(tokens, user, is_new_user)
