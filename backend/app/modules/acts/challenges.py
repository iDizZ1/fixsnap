"""Отдельные одноразовые коды подписи с ограничением выдачи и попыток."""

import hashlib
import hmac
import secrets
from datetime import UTC, datetime, timedelta
from math import ceil
from uuid import UUID, uuid4

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.exceptions import InvalidStateError, RateLimitedError, ServiceUnavailableError
from app.integrations.otp.base import DeliveryOutcome, DeliveryResult, OtpProvider
from app.modules.acts import repository, schemas, service
from app.modules.acts.exceptions import InvalidSignatureCodeError
from app.modules.acts.models import ActRevision, SignatureChallenge
from app.modules.acts.security import signature_code_hmac
from app.modules.auth.config import AuthSettings
from app.modules.auth.enums import DeliveryStatus, RateLimitScope
from app.modules.auth.errors import AuthError
from app.modules.auth.otp_codes import select_otp_code, validate_demo_recipient
from app.modules.auth.rate_limits import consume_rate_limit


def actor_phone(context: repository.LockedContext) -> str:
    return next(user.phone_e164 for _, user in context.participants if user.id == context.actor_id)


def _digest(
    settings: AuthSettings, challenge_id: UUID, revision: ActRevision,
    actor_id: UUID, phone: str, code: str,
) -> bytes:
    return signature_code_hmac(
        settings.otp_hmac_secret.get_secret_value().encode(), challenge_id,
        revision.id, revision.sha256, actor_id, phone, code,
    )


def _rate_limit(
    db: Session, settings: AuthSettings, actor_id: UUID, client_ip: str, *, verify: bool,
) -> None:
    # Используем существующую атомарную таблицу лимитов, но отдельные subject HMAC
    # для подписи. Запрос подписи не расходует лимит входа и наоборот.
    if verify:
        scopes = (RateLimitScope.VERIFY_IP, RateLimitScope.VERIFY_PHONE)
        limits = (settings.verify_ip_limit, settings.verify_phone_limit)
        window = settings.verify_window_seconds
    else:
        scopes = (RateLimitScope.SEND_IP, RateLimitScope.SEND_PHONE)
        limits = (settings.send_ip_limit, settings.send_phone_limit)
        window = settings.send_window_seconds
    now = datetime.now(UTC)
    secret = settings.rate_limit_secret.get_secret_value().encode()
    subjects = (f"act-signature:ip:{client_ip}", f"act-signature:user:{actor_id}")
    try:
        for scope, limit, subject in zip(scopes, limits, subjects, strict=True):
            consume_rate_limit(
                db, scope=scope, subject=subject, secret=secret,
                limit=limit, window_seconds=window, now=now,
            )
    except AuthError:
        # До этой точки изменены только счётчики. Не теряем успешно учтённые запросы.
        db.commit()
        raise


def _check_demo_recipient(db: Session, settings: AuthSettings, phone: str) -> None:
    try:
        validate_demo_recipient(settings, phone)
    except AuthError:
        # Сохраняем лимиты; challenge и прикладные данные ещё не изменены.
        db.commit()
        raise


def _finish_delivery(db: Session, challenge_id: UUID, delivery: DeliveryResult) -> None:
    with service.mutation(db):
        challenge = db.get(
            SignatureChallenge, challenge_id, with_for_update=True, populate_existing=True,
        )
        if (
            challenge is None or challenge.delivery_status != DeliveryStatus.PENDING
            or challenge.invalidated_at is not None or challenge.consumed_at is not None
            or challenge.expires_at <= datetime.now(UTC)
        ):
            raise ServiceUnavailableError()
        challenge.delivery_status = {
            DeliveryOutcome.ACCEPTED: DeliveryStatus.SENT,
            DeliveryOutcome.REJECTED: DeliveryStatus.FAILED,
            DeliveryOutcome.UNKNOWN: DeliveryStatus.UNKNOWN,
        }[delivery.outcome]
    if delivery.outcome != DeliveryOutcome.ACCEPTED:
        raise ServiceUnavailableError()


def request_signature_code(
    db: Session, actor_id: UUID, contract_id: UUID, revision_id: UUID,
    command: schemas.RevisionCommand, settings: AuthSettings, provider: OtpProvider,
    client_ip: str,
) -> schemas.SignatureChallengeIssued:
    with service.mutation(db):
        context = repository.lock_context(db, contract_id, actor_id)
        _, revision = repository.lock_revision(db, contract_id, revision_id)
        active = service.require_signable(db, context, revision, command.expected_sha256)
        if any(signature.user_id == actor_id for signature in active):
            raise InvalidStateError("Участник уже подписал эту редакцию")
        # Один cooldown для пользователя, в том числе при смене договора/редакции.
        lock_key = hashlib.sha256(f"act-signature:{actor_id}".encode()).digest()[:8]
        db.execute(select(func.pg_advisory_xact_lock(int.from_bytes(lock_key, "big", signed=True))))
        _rate_limit(db, settings, actor_id, client_ip, verify=False)
        phone = actor_phone(context)
        _check_demo_recipient(db, settings, phone)
        now = datetime.now(UTC)
        latest = db.scalar(select(SignatureChallenge.created_at).where(
            SignatureChallenge.actor_id == actor_id,
        ).order_by(SignatureChallenge.created_at.desc()).limit(1))
        cooldown = timedelta(seconds=settings.otp_resend_seconds)
        if latest is not None and latest + cooldown > now:
            db.commit()
            raise RateLimitedError(ceil((latest + cooldown - now).total_seconds()))
        previous = db.scalar(select(SignatureChallenge).where(
            SignatureChallenge.revision_id == revision_id, SignatureChallenge.actor_id == actor_id,
        ).order_by(SignatureChallenge.created_at.desc(), SignatureChallenge.id.desc()).limit(1))
        code = select_otp_code(
            settings, "signature", lambda: f"{secrets.randbelow(1_000_000):06d}",
            lambda candidate: previous is not None and hmac.compare_digest(
                previous.code_hmac,
                _digest(settings, previous.id, revision, actor_id, phone, candidate),
            ),
        )
        repository.invalidate_challenges(db, revision_id, now, actor_id=actor_id)
        challenge_id = uuid4()
        expires_at = now + timedelta(seconds=settings.otp_ttl_seconds)
        db.add(SignatureChallenge(
            id=challenge_id, revision_id=revision_id, actor_id=actor_id,
            code_hmac=_digest(settings, challenge_id, revision, actor_id, phone, code),
            delivery_status=DeliveryStatus.PENDING, created_at=now, expires_at=expires_at,
            max_attempts=settings.otp_max_attempts,
        ))
        digest = revision.sha256
    # Вызов внешнего провайдера только после commit, без блокировок договора/описи.
    delivery = DeliveryResult(DeliveryOutcome.UNKNOWN)
    ttl = max(0, ceil((expires_at - datetime.now(UTC)).total_seconds()))
    if ttl:
        try:
            delivery = provider.send_code(
                phone, code, ttl_seconds=ttl, timeout_seconds=settings.otp_timeout_seconds,
            )
        except (TimeoutError, OSError):
            pass
    _finish_delivery(db, challenge_id, delivery)
    finished = datetime.now(UTC)
    return schemas.SignatureChallengeIssued(
        challenge_id=challenge_id, revision_id=revision_id, sha256=digest,
        expires_in=max(0, ceil((expires_at - finished).total_seconds())),
        resend_after=max(0, ceil((now + cooldown - finished).total_seconds())),
    )


def verify_signature_code(
    db: Session, context: repository.LockedContext, revision: ActRevision,
    command: schemas.SignCommand, settings: AuthSettings, client_ip: str,
) -> SignatureChallenge:
    """Проверяет код под lock; правильный код потребляет вызывающий сервис в своей транзакции."""
    _rate_limit(db, settings, context.actor_id, client_ip, verify=True)
    _check_demo_recipient(db, settings, actor_phone(context))
    challenge = db.scalar(select(SignatureChallenge).where(
        SignatureChallenge.id == command.challenge_id,
        SignatureChallenge.revision_id == revision.id,
        SignatureChallenge.actor_id == context.actor_id,
    ).with_for_update(of=SignatureChallenge).execution_options(populate_existing=True))
    now = datetime.now(UTC)
    if (
        challenge is None or challenge.delivery_status != DeliveryStatus.SENT
        or challenge.consumed_at is not None or challenge.invalidated_at is not None
        or challenge.expires_at <= now or challenge.attempts_used >= challenge.max_attempts
    ):
        db.commit()
        raise InvalidSignatureCodeError()
    expected = _digest(
        settings, challenge.id, revision, context.actor_id, actor_phone(context), command.code,
    )
    if not hmac.compare_digest(challenge.code_hmac, expected):
        challenge.attempts_used += 1
        if challenge.attempts_used >= challenge.max_attempts:
            challenge.invalidated_at = now
        # Не откатываем счётчик неверных кодов. Прикладных изменений ещё нет.
        db.commit()
        raise InvalidSignatureCodeError()
    return challenge
