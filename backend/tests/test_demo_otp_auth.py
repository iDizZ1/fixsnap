from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from threading import Barrier
from uuid import UUID

import pytest
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.integrations.otp.fake import FakeOtpProvider
from app.modules.auth.dependencies import get_configured_auth_settings
from app.modules.auth.enums import DeliveryChannel, RateLimitScope
from app.modules.auth.errors import AuthError
from app.modules.auth.models import AuthChallenge, AuthRateLimit, AuthSession
from app.modules.auth.router import get_otp_provider
from app.modules.auth.service import request_login_code, resend_login_code, verify_login_code
from app.modules.users.models import User

AUTH = "/api/v1/auth"
OUTSIDE = "+12025550103"
SMS = {"channel": DeliveryChannel.SMS, "client_ip": "192.0.2.11"}


def issue(client, phone):
    response = client.post(f"{AUTH}/sms/challenges", json={"phone": phone})
    assert response.status_code == 201
    assert response.headers["cache-control"] == "no-store"
    assert set(response.json()) == {"challenge_id", "expires_in", "resend_after"}
    return UUID(response.json()["challenge_id"])


def verify(client, challenge, code):
    return client.post(f"{AUTH}/sms/verify", json={"challenge_id": str(challenge), "code": code})


def test_demo_both_users_login_refresh_logout(demo_client, demo_settings, db_session, caplog):
    ids = set()
    secret_values = list(demo_settings.demo_code_pair("login"))
    for phone_setting in (demo_settings.demo_owner_phone, demo_settings.demo_tenant_phone):
        phone = phone_setting.get_secret_value()
        secret_values.append(phone)
        challenge = issue(demo_client, phone)
        row = db_session.get(AuthChallenge, challenge)
        assert row.provider == "demo"
        assert db_session.scalar(select(User.id).where(User.phone_e164 == phone)) is None
        response = verify(demo_client, challenge, demo_settings.demo_code_pair("login")[0])
        assert response.status_code == 200 and response.headers["cache-control"] == "no-store"
        payload = response.json()
        ids.add(payload["user"]["id"])
        assert bool(payload["user"]["phone_e164"] == phone)
        assert payload["is_new_user"] is True
        replay = verify(demo_client, challenge, demo_settings.demo_code_pair("login")[0])
        assert replay.status_code == 422

        refresh = demo_client.post(
            f"{AUTH}/refresh", json={"refresh_token": payload["refresh_token"]},
        )
        assert refresh.status_code == 200
        secret_values.extend((payload["access_token"], payload["refresh_token"]))
        tokens = refresh.json()
        secret_values.extend((tokens["access_token"], tokens["refresh_token"]))
        headers = {"Authorization": f"Bearer {tokens['access_token']}"}
        assert demo_client.post(f"{AUTH}/logout", headers=headers).status_code == 204
        assert demo_client.post(f"{AUTH}/logout", headers=headers).status_code == 401
    assert len(ids) == 2
    assert all(value not in caplog.text for value in secret_values)


def test_demo_auth_resend_rotates_and_rejects_old_challenges(
    db_session, demo_client, demo_settings,
):
    first_code, second_code = demo_settings.demo_code_pair("login")
    phone = demo_settings.demo_owner_phone.get_secret_value()
    first = issue(demo_client, phone)
    path = f"{AUTH}/sms/challenges/{first}/resend"
    limited = demo_client.post(path)
    assert limited.status_code == 429 and int(limited.headers["Retry-After"]) > 0
    wrong_purpose = verify(demo_client, first, demo_settings.demo_code_pair("signature")[0])
    assert wrong_purpose.status_code == 422
    row = db_session.get(AuthChallenge, first)
    row.created_at -= timedelta(seconds=demo_settings.otp_resend_seconds + 1)
    db_session.commit()
    resent = demo_client.post(path)
    assert resent.status_code == 201
    second = UUID(resent.json()["challenge_id"])
    assert second != first
    assert db_session.get(AuthChallenge, first).invalidated_at is not None
    assert verify(demo_client, first, first_code).status_code == 422
    assert verify(demo_client, second, first_code).status_code == 422
    row = db_session.get(AuthChallenge, second)
    row.created_at -= timedelta(seconds=demo_settings.otp_resend_seconds + 1)
    db_session.commit()
    again = demo_client.post(f"{AUTH}/sms/challenges/{second}/resend")
    assert again.status_code == 201
    third = UUID(again.json()["challenge_id"])
    assert third not in (first, second)
    assert verify(demo_client, second, second_code).status_code == 422
    assert verify(demo_client, third, second_code).status_code == 422
    assert verify(demo_client, third, first_code).status_code == 200


def test_demo_second_code_is_valid_after_resend(db_session, demo_client, demo_settings):
    first = issue(demo_client, demo_settings.demo_tenant_phone.get_secret_value())
    row = db_session.get(AuthChallenge, first)
    row.created_at -= timedelta(seconds=demo_settings.otp_resend_seconds + 1)
    db_session.commit()
    response = demo_client.post(f"{AUTH}/sms/challenges/{first}/resend")
    assert response.status_code == 201
    second = UUID(response.json()["challenge_id"])
    code = demo_settings.demo_code_pair("login")[1]
    assert verify(demo_client, second, code).status_code == 200


def test_demo_rejects_non_allowlisted_phone_and_charges_limits(
    db_session, demo_client, demo_settings,
):
    settings = demo_settings.model_copy(update={"send_phone_limit": 1})
    demo_client.app.dependency_overrides[get_configured_auth_settings] = lambda: settings
    path = f"{AUTH}/sms/challenges"
    denied = demo_client.post(path, json={"phone": OUTSIDE})
    assert denied.status_code == 422 and denied.json()["error"]["code"] == "VALIDATION_ERROR"
    assert denied.json()["error"]["details"] == {}
    limited = demo_client.post(path, json={"phone": OUTSIDE})
    assert limited.status_code == 429 and int(limited.headers["Retry-After"]) > 0
    assert db_session.scalar(select(func.count()).select_from(AuthChallenge)) == 0
    assert db_session.scalar(select(func.count()).select_from(User)) == 0
    assert db_session.scalar(select(AuthRateLimit.requests_count).where(
        AuthRateLimit.scope == RateLimitScope.SEND_IP,
    )) == 2


def test_demo_rejects_resend_and_verify_for_preexisting_outside_challenge(
    db_session, demo_client, auth_settings,
):
    fake = FakeOtpProvider()
    previous = request_login_code(db_session, auth_settings, fake, phone=OUTSIDE, **SMS)
    row = db_session.get(AuthChallenge, previous.challenge_id)
    row.created_at -= timedelta(minutes=2)
    db_session.commit()
    path = f"{AUTH}/sms/challenges/{previous.challenge_id}/resend"
    assert demo_client.post(path).json()["error"]["code"] == "VALIDATION_ERROR"
    denied = verify(demo_client, previous.challenge_id, fake.last_code)
    assert denied.status_code == 422 and denied.json()["error"]["code"] == "VALIDATION_ERROR"
    row = db_session.get(AuthChallenge, previous.challenge_id)
    assert row.consumed_at is None and row.invalidated_at is None
    assert db_session.scalar(select(func.count()).select_from(AuthChallenge)) == 1
    assert db_session.scalar(select(func.count()).select_from(User)) == 0


@pytest.mark.parametrize("failure", ["expired", "attempts", "disabled"])
def test_demo_login_errors(db_session, demo_client, demo_settings, auth_settings, failure):
    challenge = issue(demo_client, demo_settings.demo_owner_phone.get_secret_value())
    row = db_session.get(AuthChallenge, challenge)
    if failure == "expired":
        elapsed = timedelta(seconds=demo_settings.otp_ttl_seconds + 1)
        row.created_at -= elapsed
        row.expires_at -= elapsed
        db_session.commit()
    elif failure == "attempts":
        wrong = demo_settings.demo_code_pair("signature")[1]
        for _ in range(demo_settings.otp_max_attempts):
            assert verify(demo_client, challenge, wrong).status_code == 422
        assert row.attempts_used == row.max_attempts and row.invalidated_at is not None
    else:
        demo_client.app.dependency_overrides[get_configured_auth_settings] = lambda: auth_settings
    denied = verify(demo_client, challenge, demo_settings.demo_code_pair("login")[0])
    assert denied.status_code == 422 and denied.json()["error"]["code"] == "INVALID_CODE"
    assert row.consumed_at is None
    assert db_session.scalar(select(func.count()).select_from(User)) == 0


@pytest.mark.parametrize("race", ["verify", "resend"])
def test_demo_concurrent_auth_consumes_at_most_once(concurrent_auth_engine, demo_settings, race):
    engine = concurrent_auth_engine
    code = demo_settings.demo_code_pair("login")[0]
    with Session(engine) as db:
        issued = request_login_code(
            db, demo_settings, get_otp_provider(demo_settings),
            phone=demo_settings.demo_owner_phone.get_secret_value(), **SMS,
        )
        row = db.get(AuthChallenge, issued.challenge_id)
        row.created_at -= timedelta(seconds=demo_settings.otp_resend_seconds + 1)
        db.commit()

    barrier = Barrier(2)

    def perform(action):
        with Session(engine) as db:
            barrier.wait(timeout=10)
            try:
                if action == "verify":
                    verify_login_code(
                        db, demo_settings, challenge_id=issued.challenge_id, code=code, **SMS,
                    )
                else:
                    resend_login_code(
                        db, demo_settings, get_otp_provider(demo_settings),
                        challenge_id=issued.challenge_id, **SMS,
                    )
            except AuthError as error:
                assert error.code in {"INVALID_CODE", "INVALID_STATE"}
                return False
            return True

    with ThreadPoolExecutor(max_workers=2) as pool:
        assert sorted(pool.map(perform, ("verify", race))) == [False, True]
    with Session(engine) as db:
        row = db.get(AuthChallenge, issued.challenge_id)
        count = db.scalar(select(func.count()).select_from(AuthSession))
        if row.consumed_at is not None:
            assert count == 1 and row.invalidated_at is None
        else:
            assert race == "resend" and count == 0 and row.invalidated_at is not None
            active = db.scalar(select(AuthChallenge).where(
                AuthChallenge.id != row.id, AuthChallenge.invalidated_at.is_(None),
                AuthChallenge.consumed_at.is_(None),
            ))
            assert active is not None
            verify_login_code(
                db, demo_settings, challenge_id=active.id,
                code=demo_settings.demo_code_pair("login")[1], **SMS,
            )
