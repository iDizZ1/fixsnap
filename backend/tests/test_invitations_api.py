from fastapi.testclient import TestClient

from app.db.session import get_db
from app.main import create_app
from app.modules.auth.dependencies import get_configured_auth_settings, get_current_user
from app.modules.auth.errors import AuthError
from app.modules.invitations import service
from app.modules.invitations.config import get_invitation_settings
from tests.test_invitations_security import invitation_settings as _invitation_settings  # noqa: F401
from tests.test_invitations_service import scenario as _scenario  # noqa: F401


def test_invitation_api(scenario, invitation_settings):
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
        issued = created.json()
        details = client.get(f"{path}/{issued['id']}").json()
        assert details["id"] == issued["id"]
        assert {"token", "code", "invite_url", "code_hmac", "token_hash"}.isdisjoint(details)
        assert client.get(path, params={"limit": 1, "offset": 1}).json()["items"] == []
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
        accepted = client.post("/api/v1/invitations/accept", json={"token": issued["token"]})
        assert accepted.status_code == 200
        assert accepted.json()["role"] == "TENANT"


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
    phone = "+12025550144"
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
