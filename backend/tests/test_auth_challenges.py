from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from threading import Barrier
from uuid import uuid4

import pytest
from sqlalchemy import func, select
from sqlalchemy.engine import Engine
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.integrations.otp.base import DeliveryOutcome, DeliveryResult
from app.integrations.otp.fake import FakeOtpProvider
from app.modules.auth.config import AuthSettings
from app.modules.auth.enums import DeliveryChannel, DeliveryStatus, RateLimitScope
from app.modules.auth.errors import AuthError
from app.modules.auth.models import AuthChallenge, AuthRateLimit
from app.modules.auth.rate_limits import consume_rate_limit
from app.modules.auth.service import request_login_code, resend_login_code
from app.modules.users.models import User

SMS = {"channel": DeliveryChannel.SMS, "client_ip": "198.51.100.1"}
PHONE = "+12025550111"


def test_resend_replaces_challenge_and_keeps_limits(
    db_session, auth_settings, monkeypatch,
) -> None:
    codes = iter(["001234", "001234", "005678"])
    monkeypatch.setattr("app.modules.auth.service.generate_otp", lambda: next(codes))
    fake = FakeOtpProvider()
    first = request_login_code(db_session, auth_settings, fake, phone=PHONE, **SMS)
    assert db_session.scalar(select(User.id).where(User.phone_e164 == PHONE)) is None
    challenge = db_session.get(AuthChallenge, first.challenge_id)
    assert challenge.delivery_status == DeliveryStatus.SENT
    assert len(challenge.code_hmac) == 32 and fake.last_code.encode() != challenge.code_hmac
    with pytest.raises(AuthError, match="RATE_LIMITED") as rejected:
        resend_login_code(db_session, auth_settings, fake, challenge_id=first.challenge_id, **SMS)
    assert rejected.value.retry_after > 0

    challenge.created_at -= timedelta(minutes=2)
    db_session.commit()
    second = resend_login_code(
        db_session, auth_settings, fake, challenge_id=first.challenge_id, **SMS,
    )
    assert second.challenge_id != first.challenge_id
    assert fake.last_code == "005678"
    assert challenge.invalidated_at is not None
    with pytest.raises(AuthError, match="INVALID_STATE"):
        resend_login_code(db_session, auth_settings, fake, challenge_id=first.challenge_id, **SMS)
    assert db_session.scalar(
        select(func.sum(AuthRateLimit.requests_count))
        .where(AuthRateLimit.scope == RateLimitScope.SEND_PHONE),
    ) == 4


@pytest.mark.parametrize(
    ("outcome", "status"),
    [(DeliveryOutcome.REJECTED, DeliveryStatus.FAILED),
     (DeliveryOutcome.UNKNOWN, DeliveryStatus.UNKNOWN)],
)
def test_delivery_failure_commits_reservation(
    db_session, auth_settings, outcome, status,
) -> None:
    class Provider(FakeOtpProvider):
        def send_code(self, *args, **kwargs) -> DeliveryResult:
            return DeliveryResult(outcome)

    fake = Provider()
    with pytest.raises(AuthError, match="SERVICE_UNAVAILABLE"):
        request_login_code(db_session, auth_settings, fake, phone=PHONE, **SMS)
    challenge = db_session.scalar(select(AuthChallenge).where(AuthChallenge.phone_e164 == PHONE))
    assert challenge.delivery_status == status
    assert challenge.last_sent_at is None
    with pytest.raises(AuthError, match="RATE_LIMITED"):
        request_login_code(db_session, auth_settings, fake, phone=PHONE, **SMS)


def test_late_provider_response_cannot_revive_challenge(db_session, auth_settings) -> None:
    class Provider(FakeOtpProvider):
        def send_code(self, *args, **kwargs) -> DeliveryResult:
            row = db_session.scalar(
                select(AuthChallenge).where(AuthChallenge.phone_e164 == PHONE),
            )
            assert row.delivery_status == DeliveryStatus.PENDING
            row.invalidated_at = datetime.now(UTC)
            db_session.commit()
            return DeliveryResult(DeliveryOutcome.ACCEPTED)

    with pytest.raises(AuthError, match="SERVICE_UNAVAILABLE"):
        request_login_code(db_session, auth_settings, Provider(), phone=PHONE, **SMS)
    row = db_session.scalar(select(AuthChallenge).where(AuthChallenge.phone_e164 == PHONE))
    assert row.invalidated_at is not None and row.delivery_status == DeliveryStatus.PENDING


def test_send_phone_and_ip_limits(db_session, auth_settings) -> None:
    settings = auth_settings.model_copy(update={"send_phone_limit": 1, "send_ip_limit": 2})
    fake = FakeOtpProvider()
    request_login_code(db_session, settings, fake, phone=PHONE, **SMS)
    with pytest.raises(AuthError, match="RATE_LIMITED"):
        request_login_code(db_session, settings, fake, phone=PHONE, **SMS)
    with pytest.raises(AuthError, match="RATE_LIMITED"):
        request_login_code(db_session, settings, fake, phone="+12025550112", **SMS)
    assert db_session.scalar(select(func.count()).where(
        AuthChallenge.phone_e164.in_([PHONE, "+12025550112"]),
    )) == 1


def test_concurrent_issuance_reserves_one_challenge(
    concurrent_auth_engine: Engine, auth_settings: AuthSettings,
) -> None:
    phone = "+12025550113"
    start = Barrier(2)

    def request(client_ip: str) -> str | None:
        with Session(concurrent_auth_engine) as db:
            fake = FakeOtpProvider()
            start.wait(timeout=5)
            try:
                request_login_code(
                    db, auth_settings, fake, phone=phone,
                    channel=DeliveryChannel.SMS, client_ip=client_ip,
                )
            except AuthError as error:
                assert error.code == "RATE_LIMITED"
            return fake.last_code

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(request, ["198.51.100.13", "198.51.100.14"]))
    assert sum(code is not None for code in results) == 1


def test_rate_counter_is_atomic(concurrent_auth_engine: Engine) -> None:
    start = Barrier(2)
    now = datetime.now(UTC)
    subject = str(uuid4())

    def consume(_: int) -> bool:
        with Session(concurrent_auth_engine) as db:
            start.wait(timeout=5)
            try:
                consume_rate_limit(
                    db, scope=RateLimitScope.VERIFY_IP, subject=subject, secret=b"x" * 32,
                    limit=1, window_seconds=900, now=now,
                )
            except AuthError as error:
                assert error.code == "RATE_LIMITED"
                return False
            db.commit()
            return True

    with ThreadPoolExecutor(max_workers=2) as pool:
        assert sorted(pool.map(consume, range(2))) == [False, True]


def test_database_rejects_second_open_challenge(db_session, auth_settings) -> None:
    first = request_login_code(
        db_session, auth_settings, FakeOtpProvider(), phone=PHONE, **SMS,
    )
    row = db_session.get(AuthChallenge, first.challenge_id)
    with pytest.raises(IntegrityError) as error, db_session.begin_nested():
        db_session.add(AuthChallenge(
            phone_e164=PHONE, provider="fake", code_hmac=row.code_hmac,
            expires_at=row.expires_at, max_attempts=5,
        ))
        db_session.flush()
    assert error.value.orig.diag.constraint_name == "uq_auth_challenges_open_phone_purpose"
