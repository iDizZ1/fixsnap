from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.exc import OperationalError

from app.db.session import get_db
from app.main import create_app
from app.modules.auth.dependencies import get_current_user
from tests.contracts.helpers import contract_counts, make_property, make_user

PATH = "/api/v1/contracts"
PROPERTY_PATH = "/api/v1/properties"
TERMS = {"starts_on": "2026-12-10", "ends_on": "2027-12-10", "deposit_minor": 3000000}


@pytest.mark.parametrize(("method", "path", "body"), [
    ("POST", f"{PROPERTY_PATH}/{uuid4()}/contracts", {}),
    ("GET", PATH, None),
    ("GET", f"{PATH}/{uuid4()}", None),
    ("PATCH", f"{PATH}/{uuid4()}", {}),
    ("GET", f"{PATH}/{uuid4()}/participants", None),
    ("POST", f"{PATH}/{uuid4()}/cancel", None),
])
def test_contract_endpoints_require_bearer(method, path, body):
    app = create_app()

    def unexpected_db():
        pytest.fail("Запрос без токена обратился к БД")

    app.dependency_overrides[get_db] = unexpected_db
    with TestClient(app) as client:
        response = client.request(method, path, json=body) if body is not None else (
            client.request(method, path)
        )
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "UNAUTHORIZED"
    assert response.headers["WWW-Authenticate"] == "Bearer"


def test_create_read_patch_participants_and_cancel_with_real_jwt(db_session, contract_api_client):
    client, headers_for = contract_api_client
    owner = make_user(db_session, "+79990000231", name="Владелец")
    property_ = make_property(db_session, owner)
    headers = headers_for(owner)
    created = client.post(f"{PROPERTY_PATH}/{property_.id}/contracts", headers=headers, json=TERMS)
    assert created.status_code == 201 and created.headers["Cache-Control"] == "no-store"
    result = created.json()
    path = f"{PATH}/{result['contract_id']}"
    assert result["contract"]["inventory_id"] == result["inventory_id"]
    assert result["inventory_revision"] == 1
    assert result["contract"]["display_status"] == "DRAFT_INVENTORY"
    detail = client.get(path, headers=headers)
    assert detail.status_code == 200 and detail.json() == result["contract"]
    assert detail.headers["Cache-Control"] == "no-store"
    listing = client.get(PATH, headers=headers, params={"role": "OWNER", "status": "DRAFT"})
    assert listing.status_code == 200 and listing.headers["Cache-Control"] == "no-store"
    assert listing.json()["total"] == 1
    assert listing.json()["items"][0]["id"] == result["contract_id"]
    assert "participants" not in listing.json()["items"][0]
    participants = client.get(f"{path}/participants", headers=headers)
    assert participants.status_code == 200 and participants.headers["Cache-Control"] == "no-store"
    assert participants.json()["items"] == detail.json()["participants"]
    patched = client.patch(path, headers=headers, json={"deposit_minor": None})
    assert patched.status_code == 200 and patched.headers["Cache-Control"] == "no-store"
    assert patched.json()["deposit_minor"] is None
    assert patched.json()["starts_on"] == TERMS["starts_on"]
    cancelled = client.post(f"{path}/cancel", headers=headers)
    assert cancelled.status_code == 200 and cancelled.headers["Cache-Control"] == "no-store"
    assert cancelled.json()["lifecycle_status"] == cancelled.json()["display_status"] == "CANCELLED"
    assert client.get(path, headers=headers).json() == cancelled.json()
    assert client.post(f"{path}/cancel", headers=headers).status_code == 409
    assert contract_counts(db_session) == (1, 1, 1)


def test_roles_and_access_are_enforced_at_http_boundary(contract_scenario, contract_api_client):
    s = contract_scenario
    client, headers_for = contract_api_client
    owner, tenant, outsider, manager = (
        headers_for(actor) for actor in (s.owner, s.tenant, s.outsider, s.manager_only)
    )
    path = f"{PATH}/{s.draft.id}"
    unknown = client.get(f"{PATH}/{uuid4()}", headers=outsider)
    for suffix in ("", "/participants"):
        foreign = client.get(f"{path}{suffix}", headers=outsider)
        assert foreign.status_code == unknown.status_code == 404
        assert foreign.json() == unknown.json()
    assert client.get(f"{PATH}/{s.foreign.id}", headers=manager).status_code == 404
    assert client.get(path, headers=tenant).json()["my_role"] == "TENANT"
    assert client.patch(path, headers=tenant, json={"deposit_minor": 1}).status_code == 403
    assert client.post(f"{path}/cancel", headers=tenant).status_code == 403
    assert client.post(f"{path}/cancel", headers=owner).status_code == 409
    assert client.patch(path, headers=outsider, json={"deposit_minor": 1}).status_code == 404
    assert client.post(f"{path}/cancel", headers=outsider).status_code == 404
    create_path = f"{PROPERTY_PATH}/{s.property.id}/contracts"
    assert client.post(create_path, headers=tenant, json={}).status_code == 403
    assert client.post(create_path, headers=outsider, json={}).status_code == 404
    assert client.get(path, headers=owner).json()["deposit_minor"] is None


def test_filters_and_pagination_use_membership(contract_scenario, contract_api_client):
    s = contract_scenario
    client, headers_for = contract_api_client
    headers = headers_for(s.owner)
    response = client.get(PATH, headers=headers, params={
        "role": "OWNER", "status": "ARCHIVED", "property_id": str(s.property.id),
    })
    assert response.status_code == 200 and response.json()["total"] == 1
    assert response.json()["items"][0]["id"] == str(s.archived.id)
    response = client.get(PATH, headers=headers, params={"role": "TENANT"})
    assert response.json()["items"][0]["id"] == str(s.reversed_roles.id)
    pages = [client.get(PATH, headers=headers, params={"limit": 1, "offset": offset}).json()
             for offset in range(4)]
    assert all(page["total"] == 3 for page in pages)
    assert len({page["items"][0]["id"] for page in pages[:3]}) == 3
    assert not pages[3]["items"]


@pytest.mark.parametrize("params", [
    {"role": "ADMIN"}, {"status": "UNKNOWN"}, {"property_id": "invalid"},
    {"limit": 0}, {"limit": 101}, {"offset": -1}, {"offset": 2_147_483_648},
])
def test_invalid_filters(contract_scenario, contract_api_client, params):
    client, headers_for = contract_api_client
    response = client.get(PATH, headers=headers_for(contract_scenario.owner), params=params)
    assert response.status_code == 422 and response.json()["error"]["code"] == "VALIDATION_ERROR"


@pytest.mark.parametrize("body", [
    {"lifecycle_status": "ACTIVE"}, {"role": "OWNER"}, {"archived_at": None},
    {"deposit_minor": True}, {"deposit_minor": -1}, {"starts_on": "2026-02-30"},
    {"starts_on": "2027-01-01", "ends_on": "2026-12-01"},
])
def test_invalid_patch_preserves_data(contract_scenario, contract_api_client, body):
    s = contract_scenario
    client, headers_for = contract_api_client
    headers = headers_for(s.owner)
    path = f"{PATH}/{s.draft.id}"
    before = client.get(path, headers=headers).json()
    response = client.patch(path, headers=headers, json=body)
    assert response.status_code == 422 and response.json()["error"]["code"] == "VALIDATION_ERROR"
    assert client.get(path, headers=headers).json() == before


def test_invalid_partial_date_range_and_create_roll_back(
    db_session, contract_scenario, contract_api_client,
):
    s = contract_scenario
    client, headers_for = contract_api_client
    headers = headers_for(s.owner)
    path = f"{PATH}/{s.draft.id}"
    assert client.patch(path, headers=headers, json=TERMS).status_code == 200
    before = client.get(path, headers=headers).json()
    response = client.patch(path, headers=headers, json={"ends_on": "2026-12-09"})
    assert response.status_code == 422 and response.json()["error"]["code"] == "VALIDATION_ERROR"
    assert client.get(path, headers=headers).json() == before
    counts = contract_counts(db_session)
    response = client.post(f"{PROPERTY_PATH}/{s.property.id}/contracts", headers=headers,
                           json={"currency": "USD"})
    assert response.status_code == 422
    assert contract_counts(db_session) == counts


@pytest.mark.parametrize("reason", ["expired", "revoked", "inactive"])
def test_invalid_sessions_cannot_read_or_write(
    db_session, contract_scenario, contract_api_client, auth_settings, reason,
):
    s = contract_scenario
    client, headers_for = contract_api_client
    now = datetime.now(UTC)
    headers = headers_for(s.owner, now=(
        now - timedelta(seconds=auth_settings.access_ttl_seconds + 60)
        if reason == "expired" else now
    ))
    if reason == "revoked":
        assert client.post("/api/v1/auth/logout", headers=headers).status_code == 204
    elif reason == "inactive":
        s.owner.deactivated_at = now
        db_session.commit()
    for method, path, kwargs in [
        ("GET", PATH, {}),
        ("PATCH", f"{PATH}/{s.draft.id}", {"json": {"deposit_minor": 1}}),
        ("POST", f"{PROPERTY_PATH}/{s.property.id}/contracts", {"json": {}}),
    ]:
        response = client.request(method, path, headers=headers, **kwargs)
        assert response.status_code == 401
        assert response.headers["WWW-Authenticate"] == "Bearer"
    assert s.draft.deposit_minor is None
    assert contract_counts(db_session) == (4, 6, 4)


def test_database_unavailable_uses_global_error_handler():
    app = create_app()
    app.dependency_overrides[get_current_user] = lambda: object()

    def unavailable_db():
        raise OperationalError("SELECT sensitive_value", {"secret": "test-secret"}, RuntimeError())

    app.dependency_overrides[get_db] = unavailable_db
    with TestClient(app) as client:
        response = client.get(PATH)
    assert response.status_code == 503
    assert response.json()["error"]["code"] == "SERVICE_UNAVAILABLE"
    assert "test-secret" not in response.text and "sensitive_value" not in response.text


def test_contract_routes_are_documented():
    paths = create_app().openapi()["paths"]
    assert "201" in paths[f"{PROPERTY_PATH}/{{property_id}}/contracts"]["post"]["responses"]
    assert {"200", "401", "403", "404", "409", "422", "503"} <= set(
        paths[f"{PATH}/{{contract_id}}/cancel"]["post"]["responses"],
    )
    assert "get" in paths[f"{PATH}/{{contract_id}}/participants"]
