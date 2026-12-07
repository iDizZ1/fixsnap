import logging
import re
from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.exc import InterfaceError, OperationalError, TimeoutError

from app.db.session import get_db
from app.main import create_app
from app.modules.auth.dependencies import get_configured_auth_settings, get_current_user
from app.modules.auth.errors import AuthError
from app.modules.auth.sessions import create_session
from app.modules.contracts.models import ContractParticipant
from app.modules.invitations import service
from app.modules.invitations.config import get_invitation_settings
from app.modules.invitations.enums import InvitationStatus
from app.modules.invitations.models import ContractInvitation
from tests.invitations.helpers import NEW_RECIPIENT_PHONE

UUID_PATTERN = re.compile(r"\b[\da-f]{8}-(?:[\da-f]{4}-){3}[\da-f]{12}\b", re.IGNORECASE)


@pytest.mark.usefixtures("fixed_invitation_secrets")
def test_invitation_api(scenario, invitation_settings, caplog):
    caplog.set_level(logging.INFO)
    db, owner, recipient, other, contract, _ = scenario
    app = create_app()
    actor = owner
    app.dependency_overrides[get_current_user] = lambda: actor
    app.dependency_overrides[get_db] = lambda: db
    app.dependency_overrides[get_invitation_settings] = lambda: invitation_settings
    path = f"/api/v1/contracts/{contract.id}/invitations"
    with TestClient(app) as client:
        created = client.post(path, json={"recipient_phone": recipient.phone_e164})
        assert created.status_code == 201
        assert created.headers["Cache-Control"] == "no-store"
        initial = created.json()
        details = client.get(f"{path}/{initial['id']}").json()
        assert details["id"] == initial["id"]
        assert {"token", "code", "invite_url", "code_hmac", "token_hash"}.isdisjoint(details)
        assert client.get(path, params={"limit": 1, "offset": 1}).json()["items"] == []
        resent = client.post(f"{path}/{initial['id']}/resend")
        assert resent.status_code == 201
        assert resent.headers["Cache-Control"] == "no-store"
        issued = resent.json()
        actor = other
        assert client.get(path).status_code == 404
        assert client.post("/api/v1/invitations/preview", json={"code": issued["code"]}).json()[
            "error"
        ]["code"] == "INVALID_INVITATION"
        actor = recipient
        preview = client.post("/api/v1/invitations/preview", json={"code": issued["code"]})
        assert preview.status_code == 200
        assert set(preview.json()) == {"invitation_id", "city", "expires_at"}
        bad = client.post(
            "/api/v1/invitations/accept", json={"token": issued["token"], "code": issued["code"]},
        )
        assert bad.status_code == 422
        assert issued["token"] not in bad.text
        assert issued["code"] not in bad.text
        accepted = client.post("/api/v1/invitations/accept", json={"token": issued["token"]})
        assert accepted.status_code == 200
        assert accepted.json()["role"] == "TENANT"
        # UUID в URL не относится к секретам и может случайно содержать шесть цифр.
        logs = UUID_PATTERN.sub("<uuid>", caplog.text)
        for credentials in (initial, issued):
            assert credentials["token"] not in logs
            assert credentials["code"] not in logs


def test_real_auth_dependency_uses_correct_error_status(auth_settings):
    app = create_app()
    app.dependency_overrides[get_configured_auth_settings] = lambda: auth_settings
    with TestClient(app) as client:
        path = "/api/v1/invitations/accept"
        response = client.post(path, json={"code": "000000"})
        assert response.status_code == 401
        assert response.headers["WWW-Authenticate"] == "Bearer"

        def disabled():
            raise AuthError("SERVICE_UNAVAILABLE")

        app.dependency_overrides[get_configured_auth_settings] = disabled
        response = client.post(path, json={"code": "000000"}, headers={
            "Authorization": "Bearer placeholder",
        })
        assert response.status_code == 503
        assert response.json()["error"]["code"] == "SERVICE_UNAVAILABLE"


def test_openapi_documents_errors():
    operation = create_app().openapi()["paths"]["/api/v1/invitations/accept"]["post"]
    assert {"200", "401", "403", "404", "409", "410", "422", "429", "503"} <= set(
        operation["responses"],
    )
    assert "Retry-After" in operation["responses"]["429"]["headers"]


def test_new_recipient_can_accept_after_otp_login(auth_client, scenario, invitation_settings):
    db, owner, _, _, contract, _ = scenario
    phone = NEW_RECIPIENT_PHONE
    issued = service.issue_invitation(
        db, invitation_settings, owner, contract.id, recipient_phone=phone,
    )
    client, fake = auth_client
    client.app.dependency_overrides[get_db] = lambda: db
    client.app.dependency_overrides[get_invitation_settings] = lambda: invitation_settings
    challenge = client.post("/api/v1/auth/sms/challenges", json={"phone": phone})
    assert challenge.status_code == 201
    verified = client.post("/api/v1/auth/sms/verify", json={
        "challenge_id": challenge.json()["challenge_id"], "code": fake.last_code,
    })
    assert verified.status_code == 200
    assert verified.json()["is_new_user"]
    headers = {"Authorization": f"Bearer {verified.json()['access_token']}"}
    path = "/api/v1/invitations/accept"
    assert client.post(path, headers=headers, json={"code": issued.code}).status_code == 200
    assert client.post("/api/v1/auth/logout", headers=headers).status_code == 204
    response = client.post(path, headers=headers, json={"code": issued.code})
    assert response.status_code == 401
    assert response.headers["WWW-Authenticate"] == "Bearer"


@pytest.mark.parametrize("reason", ["inactive_owner", "inactive_recipient", "expired", "revoked"])
def test_inactive_accounts_and_invalid_sessions_leave_contract_unchanged(
    scenario, invitation_settings, auth_settings, reason,
):
    db, owner, recipient, _, contract, another = scenario
    app = create_app()
    app.dependency_overrides[get_configured_auth_settings] = lambda: auth_settings
    app.dependency_overrides[get_invitation_settings] = lambda: invitation_settings
    app.dependency_overrides[get_db] = lambda: db
    issued = service.issue_invitation(
        db, invitation_settings, owner, contract.id, recipient_phone=recipient.phone_e164,
    )
    now = datetime.now(UTC)
    if reason == "inactive_owner":
        actor = owner
        path = f"/api/v1/contracts/{another.id}/invitations"
        body = {"recipient_phone": recipient.phone_e164}
    else:
        actor = recipient
        path = "/api/v1/invitations/accept"
        body = {"token": issued.token}
    token_time = (
        now - timedelta(seconds=auth_settings.access_ttl_seconds + 60)
        if reason == "expired" else now
    )
    tokens = create_session(db, auth_settings, actor.id, now=token_time)
    if reason.startswith("inactive"):
        actor.deactivated_at = now
    db.commit()
    headers = {"Authorization": f"Bearer {tokens.access_token}"}
    with TestClient(app) as client:
        if reason == "revoked":
            assert client.post("/api/v1/auth/logout", headers=headers).status_code == 204
        rejected = client.post(path, headers=headers, json=body)
    assert rejected.status_code == 401
    assert rejected.headers["WWW-Authenticate"] == "Bearer"
    assert rejected.json()["error"]["code"] == "UNAUTHORIZED"
    assert issued.token not in rejected.text
    stored = db.get(ContractInvitation, issued.id, populate_existing=True)
    assert stored.status == InvitationStatus.PENDING
    assert db.scalar(select(func.count()).select_from(ContractInvitation)) == 1
    assert db.scalar(select(func.count()).select_from(ContractParticipant)) == 2


@pytest.mark.parametrize("db_failure", [InterfaceError, OperationalError, TimeoutError])
def test_database_unavailable_uses_safe_global_response(invitation_settings, db_failure, caplog):
    caplog.set_level(logging.INFO)
    sent = {"token": "s" * 43}
    app = create_app()
    app.dependency_overrides[get_current_user] = lambda: object()
    app.dependency_overrides[get_invitation_settings] = lambda: invitation_settings

    def unavailable():
        if db_failure is TimeoutError:
            raise TimeoutError("test database timeout")
        raise db_failure("SELECT 1", sent, RuntimeError("test disconnected"))

    app.dependency_overrides[get_db] = unavailable
    with TestClient(app) as client:
        response = client.post("/api/v1/invitations/accept", json=sent)
    assert response.status_code == 503
    assert response.json()["error"]["code"] == "SERVICE_UNAVAILABLE"
    assert sent["token"] not in response.text
    assert sent["token"] not in caplog.text


@pytest.mark.usefixtures("fixed_invitation_secrets")
def test_rate_limit_header_and_rejected_request_preserve_invitation(
    scenario, invitation_settings, caplog,
):
    caplog.set_level(logging.INFO)
    db, owner, recipient, _, contract, _ = scenario

    issued = service.issue_invitation(
        db, invitation_settings, owner, contract.id, recipient_phone=recipient.phone_e164,
    )
    settings = invitation_settings.model_copy(update={"redeem_user_limit": 1})
    app = create_app()
    app.dependency_overrides[get_current_user] = lambda: recipient
    app.dependency_overrides[get_db] = lambda: db
    app.dependency_overrides[get_invitation_settings] = lambda: settings
    with TestClient(app) as client:
        preview = client.post("/api/v1/invitations/preview", json={"token": issued.token})
        rejected = client.post("/api/v1/invitations/accept", json={"code": issued.code})
    assert preview.status_code == 200
    assert rejected.status_code == 429
    assert rejected.headers["Retry-After"] == "900"
    assert rejected.json()["error"]["code"] == "RATE_LIMITED"
    assert issued.code not in rejected.text
    assert issued.code not in caplog.text
    assert issued.token not in caplog.text
    stored = db.get(ContractInvitation, issued.id, populate_existing=True)
    assert stored.status == InvitationStatus.PENDING
    assert db.scalar(select(func.count()).select_from(ContractParticipant)) == 2
