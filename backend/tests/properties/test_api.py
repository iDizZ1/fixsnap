from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.exc import OperationalError

from app.db.session import get_db
from app.main import create_app
from app.modules.auth.dependencies import get_current_user
from app.modules.properties.models import Property
from tests.properties.helpers import make_user

PATH = "/api/v1/properties"
BODY = {
    "city": "Москва", "address_line": "Тестовая, 10", "timezone": "Europe/Moscow",
    "area_m2": "45.50", "residential_room_count": 2,
}


@pytest.mark.parametrize(("method", "details"), [
    ("GET", False), ("POST", False), ("GET", True), ("PATCH", True),
])
def test_property_routes_require_bearer(method, details):
    app = create_app()

    def unexpected_db():
        pytest.fail("Запрос без токена обратился к БД")

    app.dependency_overrides[get_db] = unexpected_db
    path = f"{PATH}/{uuid4()}" if details else PATH
    kwargs = {"json": BODY} if method in {"POST", "PATCH"} else {}
    with TestClient(app) as client:
        response = client.request(method, path, **kwargs)
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "UNAUTHORIZED"
    assert response.headers["WWW-Authenticate"] == "Bearer"


def test_create_then_read_list_and_patch_with_real_jwt(db_session, property_api_client):
    client, headers_for = property_api_client
    actor = make_user(db_session, "+79990000121")
    headers = headers_for(actor)
    empty = client.get(PATH, headers=headers)
    assert empty.status_code == 200 and empty.json()["total"] == 0
    response = client.post(PATH, headers=headers, json=BODY)
    assert response.status_code == 201
    assert response.headers["Cache-Control"] == "no-store"
    created = response.json()
    assert created["property"]["id"] == created["property_id"]
    assert created["property"]["area_m2"] == "45.50"
    assert created["property"]["can_edit"] is True
    assert created["contract_id"] and created["inventory_id"] and created["inventory_revision"] == 1
    path = f"{PATH}/{created['property_id']}"
    detail = client.get(path, headers=headers)
    assert detail.status_code == 200 and detail.json() == created["property"]
    assert detail.headers["Cache-Control"] == "no-store"
    listed = client.get(PATH, headers=headers)
    assert listed.status_code == 200 and listed.json()["total"] == 1
    assert listed.json()["items"][0]["id"] == created["property_id"]
    assert listed.headers["Cache-Control"] == "no-store"
    patched = client.patch(path, headers=headers, json={"city": "Казань", "area_m2": None})
    assert patched.status_code == 200 and patched.headers["Cache-Control"] == "no-store"
    assert patched.json()["city"] == "Казань" and patched.json()["area_m2"] is None
    assert patched.json()["address_line"] == BODY["address_line"]
    assert client.get(path, headers=headers).json() == patched.json()


def test_permissions_pagination_and_no_contract_data_leak(property_scenario, property_api_client):
    s = property_scenario
    client, headers_for = property_api_client
    manager, tenant, outsider = (headers_for(actor) for actor in (s.manager, s.tenant, s.outsider))
    path = f"{PATH}/{s.shared.id}"
    missing = f"{PATH}/{uuid4()}"
    before = client.get(path, headers=manager).json()
    visible = client.get(path, headers=tenant)
    assert visible.status_code == 200 and visible.json()["can_edit"] is False
    assert {"contracts", "participants", "manager_user_id", "phone_e164"}.isdisjoint(visible.json())
    forbidden = client.patch(path, headers=tenant, json={"city": "Казань"})
    assert forbidden.status_code == 403 and forbidden.json()["error"]["code"] == "PERMISSION_DENIED"
    unknown = client.get(missing, headers=outsider)
    foreign = client.get(path, headers=outsider)
    assert unknown.status_code == foreign.status_code == 404
    assert unknown.json() == foreign.json()
    patch_foreign = client.patch(path, headers=outsider, json={"city": "Казань"})
    assert patch_foreign.status_code == 404 and patch_foreign.json() == foreign.json()
    assert client.get(path, headers=manager).json() == before
    tenant_page = client.get(PATH, headers=tenant).json()
    assert tenant_page["total"] == 1
    assert [item["id"] for item in tenant_page["items"]] == [str(s.shared.id)]
    pages = [client.get(PATH, headers=manager, params={"limit": 1, "offset": i}).json()
             for i in range(3)]
    assert all(page["total"] == 2 and page["limit"] == 1 for page in pages)
    assert {page["items"][0]["id"] for page in pages[:2]} == {
        str(s.shared.id), str(s.managed_only.id),
    }
    assert pages[2]["items"] == [] and pages[2]["offset"] == 2


@pytest.mark.parametrize("invalid", [
    {"manager_user_id": str(uuid4())}, {"city": None}, {"address_line": " "},
    {"timezone": "Unknown/Zone"}, {"area_m2": "0.001"}, {"residential_room_count": True},
])
def test_invalid_patch_returns_shared_error_without_changes(
    property_scenario, property_api_client, invalid,
):
    s = property_scenario
    client, headers_for = property_api_client
    headers = headers_for(s.manager)
    path = f"{PATH}/{s.shared.id}"
    before = client.get(path, headers=headers).json()
    rejected = client.patch(path, headers=headers, json=invalid)
    assert rejected.status_code == 422
    assert rejected.json()["error"]["code"] == "VALIDATION_ERROR"
    assert client.get(path, headers=headers).json() == before


@pytest.mark.parametrize("params", [
    {"limit": 0}, {"limit": 101}, {"offset": -1}, {"offset": 2_147_483_648},
])
def test_invalid_pagination(property_scenario, property_api_client, params):
    client, headers_for = property_api_client
    response = client.get(PATH, headers=headers_for(property_scenario.manager), params=params)
    assert response.status_code == 422 and response.json()["error"]["code"] == "VALIDATION_ERROR"


def test_invalid_create_and_uuid_do_not_change_database(db_session, property_api_client):
    client, headers_for = property_api_client
    actor = make_user(db_session, "+79990000122")
    headers = headers_for(actor)
    rejected = client.post(PATH, headers=headers, json=BODY | {"role": "OWNER"})
    assert rejected.status_code == 422 and rejected.json()["error"]["code"] == "VALIDATION_ERROR"
    assert db_session.scalar(select(func.count()).select_from(Property)) == 0
    bad_id = client.get(f"{PATH}/not-a-uuid", headers=headers)
    assert bad_id.status_code == 422 and bad_id.json()["error"]["code"] == "VALIDATION_ERROR"


@pytest.mark.parametrize("reason", ["expired", "revoked", "inactive"])
def test_invalid_sessions_cannot_read_or_create(
    db_session, property_scenario, property_api_client, auth_settings, reason,
):
    s = property_scenario
    client, headers_for = property_api_client
    now = datetime.now(UTC)
    headers = headers_for(s.manager, now=(
        now - timedelta(seconds=auth_settings.access_ttl_seconds + 60)
        if reason == "expired" else now
    ))
    if reason == "revoked":
        assert client.post("/api/v1/auth/logout", headers=headers).status_code == 204
    elif reason == "inactive":
        s.manager.deactivated_at = now
        db_session.commit()
    before = db_session.scalar(select(func.count()).select_from(Property))
    for response in (
        client.get(f"{PATH}/{s.shared.id}", headers=headers),
        client.post(PATH, headers=headers, json=BODY),
    ):
        assert response.status_code == 401
        assert response.json()["error"]["code"] == "UNAUTHORIZED"
        assert response.headers["WWW-Authenticate"] == "Bearer"
    assert db_session.scalar(select(func.count()).select_from(Property)) == before


def test_database_failure_uses_safe_global_error():
    app = create_app()
    app.dependency_overrides[get_current_user] = lambda: object()

    def unavailable():
        raise OperationalError("SELECT confidential", {}, RuntimeError("confidential"))

    app.dependency_overrides[get_db] = unavailable
    with TestClient(app) as client:
        response = client.get(PATH)
    assert response.status_code == 503
    assert response.json()["error"]["code"] == "SERVICE_UNAVAILABLE"
    assert "confidential" not in response.text


def test_openapi_documents_routes_and_shared_error_format():
    paths = create_app().openapi()["paths"]
    assert set(paths[PATH]) == {"get", "post"}
    assert set(paths[f"{PATH}/{{property_id}}"]) == {"get", "patch"}
    assert "201" in paths[PATH]["post"]["responses"]
    patch = paths[f"{PATH}/{{property_id}}"]["patch"]
    assert {"401", "403", "404", "422", "503"} <= set(patch["responses"])
    assert patch["security"]
    assert patch["responses"]["422"]["content"]["application/json"]["schema"]["$ref"].endswith(
        "/PropertyApiError",
    )
