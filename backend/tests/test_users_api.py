from datetime import UTC, datetime
from uuid import UUID

import pytest

from app.modules.users.models import User

PROFILE = "/api/v1/users/me"


@pytest.fixture
def profile_login(auth_client):
    client, fake = auth_client
    issued = client.post("/api/v1/auth/sms/challenges", json={"phone": "+12025550141"})
    assert issued.status_code == 201
    verified = client.post(
        "/api/v1/auth/sms/verify",
        json={"challenge_id": issued.json()["challenge_id"], "code": fake.last_code},
    )
    assert verified.status_code == 200
    login = verified.json()
    return client, login["user"], {"Authorization": f"Bearer {login['access_token']}"}


def test_profile_requires_bearer(auth_client) -> None:
    client, _ = auth_client
    response = client.get(PROFILE)
    assert response.status_code == 401
    assert response.headers["WWW-Authenticate"] == "Bearer"
    assert client.patch(PROFILE, json={"full_name": "Анна"}).status_code == 401


def test_get_and_patch_own_profile(profile_login) -> None:
    client, user, headers = profile_login
    response = client.get(PROFILE, headers=headers)
    assert response.json() == user
    assert response.headers["Cache-Control"] == "no-store"

    saved = client.patch(
        PROFILE, headers=headers, json={"full_name": " Анна ", "email": "anna@example.com"},
    )
    assert saved.json() == user | {"full_name": "Анна", "email": "anna@example.com"}
    cleared = client.patch(PROFILE, headers=headers, json={"email": None})
    assert cleared.json() == user | {"full_name": "Анна", "email": None}
    assert client.patch(PROFILE, headers=headers, json={}).json() == cleared.json()
    cleared = client.patch(PROFILE, headers=headers, json={"full_name": None})
    assert cleared.json() == user


@pytest.mark.parametrize(
    "body",
    [
        {"full_name": " "}, {"full_name": "а" * 201}, {"email": "bad-address"},
        {"role": "OWNER"}, {"phone_e164": "+12025550142"},
        {"id": "4a164407-cdd9-43dd-ab55-4494d7c6cb56"}, {"deactivated_at": None},
    ],
)
def test_profile_rejects_disallowed_updates(profile_login, body) -> None:
    client, user, headers = profile_login
    result = client.patch(PROFILE, headers=headers, json=body)
    assert result.status_code == 422
    assert result.json()["error"]["code"] == "VALIDATION_ERROR"
    assert client.get(PROFILE, headers=headers).json() == user


def test_deactivated_user_cannot_access_profile(profile_login, db_session) -> None:
    client, user, headers = profile_login
    db_session.get(User, UUID(user["id"])).deactivated_at = datetime.now(UTC)
    db_session.commit()
    assert client.get(PROFILE, headers=headers).status_code == 401
