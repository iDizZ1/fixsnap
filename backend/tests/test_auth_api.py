from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from threading import Barrier
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from app.integrations.otp.fake import FakeOtpProvider
from app.main import create_app
from app.modules.auth.config import get_auth_settings
from app.modules.auth.dependencies import get_configured_auth_settings
from app.modules.auth.enums import DeliveryChannel
from app.modules.auth.errors import AuthError
from app.modules.auth.models import AuthChallenge, AuthSession
from app.modules.auth.service import request_login_code, verify_login_code
from app.modules.users.models import User

AUTH = "/api/v1/auth"
PHONE = "+12025550131"


def issue(client: TestClient, phone: str = PHONE) -> str:
    response = client.post(f"{AUTH}/sms/challenges", json={"phone": phone})
    assert response.status_code == 201
    assert set(response.json()) == {"challenge_id", "expires_in", "resend_after"}
    return response.json()["challenge_id"]


def test_http_login_refresh_and_logout(auth_client, db_session, caplog) -> None:
    client, fake = auth_client
    challenge_id = issue(client)
    assert db_session.scalar(select(User.id).where(User.phone_e164 == PHONE)) is None
    otp = fake.last_code
    verified = client.post(f"{AUTH}/sms/verify", json={"challenge_id": challenge_id, "code": otp})
    assert verified.status_code == 200
    assert verified.headers["Cache-Control"] == "no-store"
    first = verified.json()
    assert first["is_new_user"] is True
    assert first["user"] == {
        "id": str(db_session.scalar(select(User.id).where(User.phone_e164 == PHONE))),
        "full_name": None, "email": None, "phone_e164": PHONE,
    }
    replay = client.post(f"{AUTH}/sms/verify", json={"challenge_id": challenge_id, "code": otp})
    assert replay.json()["error"]["code"] == "INVALID_CODE"
    refresh_body = {"refresh_token": first["refresh_token"]}
    refreshed = client.post(f"{AUTH}/refresh", json=refresh_body)
    assert refreshed.status_code == 200
    assert first["refresh_token"] != refreshed.json()["refresh_token"]
    assert client.post(f"{AUTH}/refresh", json=refresh_body).status_code == 401

    headers = {"Authorization": f"Bearer {refreshed.json()['access_token']}"}
    logged_out = client.post(f"{AUTH}/logout", headers=headers)
    assert logged_out.status_code == 204 and logged_out.content == b""
    rejected = client.post(f"{AUTH}/logout", headers=headers)
    assert rejected.status_code == 401
    assert rejected.headers["WWW-Authenticate"] == "Bearer"
    assert otp not in caplog.text and PHONE not in caplog.text
    assert first["access_token"] not in caplog.text
    assert first["refresh_token"] not in caplog.text


def test_wrong_attempts_persist_and_lock_code(auth_client, db_session) -> None:
    client, fake = auth_client
    challenge_id = issue(client)
    code = fake.last_code
    wrong = "000000" if code != "000000" else "000001"
    for _ in range(5):
        response = client.post(
            f"{AUTH}/sms/verify", json={"challenge_id": challenge_id, "code": wrong},
        )
        assert response.status_code == 422 and response.json()["error"]["code"] == "INVALID_CODE"
    row = db_session.get(AuthChallenge, UUID(challenge_id))
    assert row.attempts_used == 5 and row.invalidated_at
    assert client.post(
        f"{AUTH}/sms/verify", json={"challenge_id": challenge_id, "code": code},
    ).status_code == 422


@pytest.mark.parametrize("state", ["expired", "channel"])
def test_verify_rejects_ineligible_challenge(auth_client, db_session, state) -> None:
    client, fake = auth_client
    challenge_id = issue(client)
    challenge = db_session.get(AuthChallenge, UUID(challenge_id))
    if state == "expired":
        challenge.created_at -= timedelta(minutes=10)
        challenge.expires_at -= timedelta(minutes=10)
    else:
        challenge.channel = DeliveryChannel.TELEGRAM
    db_session.commit()
    response = client.post(
        f"{AUTH}/sms/verify", json={"challenge_id": challenge_id, "code": fake.last_code},
    )
    assert response.status_code == 422 and response.json()["error"]["code"] == "INVALID_CODE"


@pytest.mark.parametrize("inactive", [True, False])
def test_existing_account_preserves_profile(auth_client, db_session, inactive) -> None:
    client, fake = auth_client
    before = datetime.now(UTC) - timedelta(days=1)
    user = User(
        phone_e164=PHONE, phone_verified_at=before, full_name="Анна",
        email="anna@example.com", deactivated_at=before if inactive else None,
    )
    db_session.add(user)
    db_session.commit()
    challenge_id = issue(client)
    response = client.post(
        f"{AUTH}/sms/verify", json={"challenge_id": challenge_id, "code": fake.last_code},
    )
    if inactive:
        assert response.status_code == 403
        assert response.json()["error"]["code"] == "ACCOUNT_INACTIVE"
        assert db_session.get(AuthChallenge, UUID(challenge_id)).consumed_at
        assert db_session.scalar(
            select(AuthSession.id).where(AuthSession.user_id == user.id),
        ) is None
        assert user.deactivated_at == before
    else:
        assert response.status_code == 200
        assert response.json()["is_new_user"] is False
        assert response.json()["user"]["full_name"] == "Анна"
        assert response.json()["user"]["email"] == "anna@example.com"
    assert user.phone_verified_at > before


def test_resend_http_replaces_challenge(auth_client, db_session) -> None:
    client, fake = auth_client
    original = issue(client)
    resend_path = f"{AUTH}/sms/challenges/{original}/resend"
    limited = client.post(resend_path)
    assert limited.status_code == 429 and int(limited.headers["Retry-After"]) > 0
    challenge = db_session.get(AuthChallenge, UUID(original))
    challenge.created_at -= timedelta(minutes=2)
    db_session.commit()

    resent = client.post(resend_path)
    assert resent.status_code == 201
    assert resent.json()["challenge_id"] != original
    assert client.post(resend_path).json()["error"]["code"] == "INVALID_STATE"
    assert client.post(
        f"{AUTH}/sms/verify", json={"challenge_id": original, "code": fake.last_code},
    ).json()["error"]["code"] == "INVALID_CODE"


def test_unknown_ids_consume_verify_ip_quota(auth_client, auth_settings) -> None:
    client, _ = auth_client
    settings = auth_settings.model_copy(update={"verify_ip_limit": 1})
    client.app.dependency_overrides[get_configured_auth_settings] = lambda: settings
    path = f"{AUTH}/sms/verify"
    body = {"challenge_id": str(uuid4()), "code": "012345"}
    assert client.post(path, json=body).status_code == 422
    response = client.post(path, json=body, headers={"X-Forwarded-For": "198.51.100.20"})
    assert response.status_code == 429


def test_validation_response_omits_secret_inputs(auth_client) -> None:
    client, _ = auth_client
    secret = "sensitive-value" * 10
    response = client.post(f"{AUTH}/refresh", json={"refresh_token": secret})
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"
    assert secret not in response.text


def test_missing_settings_fail_closed(monkeypatch) -> None:
    monkeypatch.setenv("AUTH_ENV", "disabled")
    get_auth_settings.cache_clear()
    try:
        with TestClient(create_app()) as client:
            response = client.post(f"{AUTH}/sms/challenges", json={"phone": PHONE})
            assert response.status_code == 503
            assert response.json()["error"]["code"] == "SERVICE_UNAVAILABLE"
    finally:
        get_auth_settings.cache_clear()


def test_production_startup_rejects_fake(monkeypatch, auth_settings) -> None:
    monkeypatch.setenv("AUTH_ENV", "production")
    monkeypatch.setenv("AUTH_ALLOW_FAKE_OTP_IN_PRODUCTION", "false")
    monkeypatch.setenv("AUTH_OTP_PROVIDER", "fake")
    for field in ("jwt_secret", "otp_hmac_secret", "rate_limit_secret"):
        secret = getattr(auth_settings, field).get_secret_value()
        monkeypatch.setenv(f"AUTH_{field.upper()}", secret)
    with pytest.raises(RuntimeError, match="Некорректная конфигурация"), TestClient(create_app()):
        pytest.fail("Запуск с тестовым провайдером в production должен быть запрещён")


def test_concurrent_verify_consumes_code_once(
    concurrent_auth_engine: Engine, auth_settings,
) -> None:
    phone = "+12025550132"
    fake = FakeOtpProvider()
    with Session(concurrent_auth_engine) as db:
        issued = request_login_code(
            db, auth_settings, fake,
            phone=phone, channel=DeliveryChannel.SMS, client_ip="198.51.100.31",
        )
    barrier = Barrier(2)

    def verify(client_ip: str) -> bool:
        with Session(concurrent_auth_engine) as db:
            barrier.wait(timeout=5)
            try:
                verify_login_code(
                    db, auth_settings, challenge_id=issued.challenge_id, code=fake.last_code,
                    channel=DeliveryChannel.SMS, client_ip=client_ip,
                )
            except AuthError as error:
                assert error.code == "INVALID_CODE"
                return False
            return True

    with ThreadPoolExecutor(max_workers=2) as pool:
        assert sorted(pool.map(verify, ["198.51.100.31", "198.51.100.32"])) == [False, True]
    with Session(concurrent_auth_engine) as db:
        assert db.scalar(
            select(func.count()).select_from(AuthSession).join(User)
            .where(User.phone_e164 == phone),
        ) == 1


def test_resend_does_not_reset_verify_phone_limit(auth_client, db_session, auth_settings) -> None:
    client, fake = auth_client
    settings = auth_settings.model_copy(update={"verify_phone_limit": 1})
    client.app.dependency_overrides[get_configured_auth_settings] = lambda: settings
    original = issue(client)
    wrong = "000000" if fake.last_code != "000000" else "000001"
    path = f"{AUTH}/sms/verify"
    assert client.post(path, json={"challenge_id": original, "code": wrong}).status_code == 422
    challenge = db_session.get(AuthChallenge, UUID(original))
    challenge.created_at -= timedelta(minutes=2)
    db_session.commit()
    resend = client.post(f"{AUTH}/sms/challenges/{original}/resend")
    assert resend.status_code == 201
    result = client.post(
        path, json={"challenge_id": resend.json()["challenge_id"], "code": fake.last_code},
    )
    assert result.status_code == 429 and result.json()["error"]["code"] == "RATE_LIMITED"
