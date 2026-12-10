from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.exc import OperationalError

from app.db.session import get_db
from app.main import create_app
from app.modules.auth.dependencies import get_current_user
from app.modules.contracts.enums import ContractStatus
from app.modules.inventory.enums import InventoryStatus

ROOT = "/api/v1/contracts/{contract_id}/inventory"
ROOM_ID = str(uuid4())
ITEM_ID = str(uuid4())
COMMANDS = [
    ("GET", "", None),
    ("POST", "/rooms", {"expected_revision": 1, "name": "Комната"}),
    ("PUT", "/rooms/order", {"expected_revision": 1, "ordered_ids": []}),
    ("GET", f"/rooms/{ROOM_ID}", None),
    ("PATCH", f"/rooms/{ROOM_ID}", {"expected_revision": 1, "name": "Комната"}),
    ("DELETE", f"/rooms/{ROOM_ID}?expected_revision=1", None),
    ("POST", f"/rooms/{ROOM_ID}/items", {"expected_revision": 1, "name": "Стол"}),
    ("PUT", f"/rooms/{ROOM_ID}/items/order", {"expected_revision": 1, "ordered_ids": []}),
    ("GET", f"/items/{ITEM_ID}", None),
    ("PATCH", f"/items/{ITEM_ID}", {"expected_revision": 1, "name": "Стол"}),
    ("DELETE", f"/items/{ITEM_ID}?expected_revision=1", None),
]


def _path(scenario):
    return ROOT.format(contract_id=scenario.contract.id)


@pytest.mark.parametrize("method,suffix,body", COMMANDS)
def test_all_routes_require_bearer(method, suffix, body):
    app = create_app()

    def unexpected_db():
        pytest.fail("Запрос без токена обратился к БД")

    app.dependency_overrides[get_db] = unexpected_db
    with TestClient(app) as client:
        response = client.request(method, ROOT.format(contract_id=uuid4()) + suffix, json=body)
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "UNAUTHORIZED"
    assert response.headers["WWW-Authenticate"] == "Bearer"


def test_full_crud_and_order_with_real_jwt(inventory_scenario, inventory_api_client):
    s = inventory_scenario
    client, headers_for = inventory_api_client
    headers = headers_for(s.owner)
    path = _path(s)
    tree = client.get(path, headers=headers)
    assert tree.status_code == 200 and tree.headers["Cache-Control"] == "no-store"
    assert tree.json()["revision"] == 1 and tree.json()["can_edit"] is True
    response = client.post(path + "/rooms", headers=headers, json={
        "name": "Ванная", "kind": "bathroom", "expected_revision": 1,
    })
    assert response.status_code == 201 and response.headers["Cache-Control"] == "no-store"
    created = response.json()
    room_id = created["room"]["id"]
    assert created["inventory_revision"] == 2 and created["room"]["items"] == []
    room_path = f"{path}/rooms/{room_id}"
    assert client.get(room_path, headers=headers).json() == created
    response = client.patch(room_path, headers=headers, json={
        "name": "Санузел", "kind": None, "expected_revision": 2,
    })
    assert response.status_code == 200 and response.json()["inventory_revision"] == 3
    response = client.post(room_path + "/items", headers=headers, json={
        "name": "Стиральная машина", "expected_revision": 3,
    })
    assert response.status_code == 201 and response.json()["item"]["condition"] is None
    item_id = response.json()["item"]["id"]
    item_path = f"{path}/items/{item_id}"
    assert client.get(item_path, headers=headers).json() == response.json()
    response = client.patch(item_path, headers=headers, json={
        "condition": "DAMAGED", "description": "Царапина", "expected_revision": 4,
    })
    assert response.status_code == 200 and response.json()["inventory_revision"] == 5
    assert response.json()["item"]["condition"] == "DAMAGED"
    room_ids = [room_id, str(s.other_room.id), str(s.room.id)]
    response = client.put(path + "/rooms/order", headers=headers, json={
        "expected_revision": 5, "ordered_ids": room_ids,
    })
    assert response.status_code == 200 and response.json() == {"inventory_revision": 6}
    response = client.put(room_path + "/items/order", headers=headers, json={
        "expected_revision": 6, "ordered_ids": [item_id],
    })
    assert response.status_code == 200 and response.json() == {"inventory_revision": 7}
    tree = client.get(path, headers=headers).json()
    assert tree["revision"] == 7 and [r["id"] for r in tree["rooms"]] == room_ids
    assert tree["rooms"][0]["items"][0]["condition"] == "DAMAGED"
    response = client.delete(item_path, headers=headers, params={"expected_revision": 7})
    assert response.status_code == 200 and response.json() == {"inventory_revision": 8}
    assert client.get(item_path, headers=headers).status_code == 404
    response = client.delete(room_path, headers=headers, params={"expected_revision": 8})
    assert response.status_code == 200 and response.json() == {"inventory_revision": 9}
    assert client.get(room_path, headers=headers).status_code == 404
    tree = client.get(path, headers=headers).json()
    assert tree["revision"] == 9 and [r["id"] for r in tree["rooms"]] == room_ids[1:]


def test_wrong_role_outsider_and_wrong_contract(inventory_scenario, inventory_api_client):
    s = inventory_scenario
    client, headers_for = inventory_api_client
    owner, tenant, outsider = [headers_for(actor) for actor in (s.owner, s.tenant, s.outsider)]
    path = _path(s)
    for suffix in ("", f"/rooms/{s.room.id}", f"/items/{s.item.id}"):
        assert client.get(path + suffix, headers=tenant).status_code == 403
        response = client.get(path + suffix, headers=outsider)
        assert response.status_code == 404 and response.json()["error"]["code"] == "NOT_FOUND"
    foreign_path = ROOT.format(contract_id=s.foreign_contract.id)
    assert client.get(foreign_path, headers=owner).status_code == 404
    for kind, foreign_id in (("rooms", s.foreign_room.id), ("items", s.foreign_item.id)):
        target = f"{path}/{kind}/{foreign_id}"
        assert client.get(target, headers=owner).status_code == 404
        assert client.patch(target, headers=owner, json={
            "expected_revision": 1, "name": "Не менять",
        }).status_code == 404
        deleted = client.delete(target, headers=owner, params={"expected_revision": 1})
        assert deleted.status_code == 404
    for headers, code in ((tenant, 403), (outsider, 404)):
        response = client.post(path + "/rooms", headers=headers, json={
            "expected_revision": 1, "name": "Не создавать",
        })
        assert response.status_code == code
    assert client.get(path, headers=owner).json()["revision"] == 1


@pytest.mark.parametrize("state", [InventoryStatus.IN_REVIEW, InventoryStatus.LOCKED])
def test_review_permissions(inventory_scenario, inventory_api_client, db_session, state):
    s = inventory_scenario
    s.inventory.status = state
    if state == InventoryStatus.LOCKED:
        s.inventory.locked_at = datetime.now(UTC)
    db_session.commit()
    client, headers_for = inventory_api_client
    path = _path(s)
    for actor, error in ((s.owner, 409), (s.tenant, 403)):
        headers = headers_for(actor)
        assert client.get(path, headers=headers).json()["can_edit"] is False
        response = client.patch(f"{path}/items/{s.item.id}", headers=headers, json={
            "expected_revision": 1, "condition": "GOOD",
        })
        assert response.status_code == error
    assert s.inventory.revision == 1


def test_cancelled_contract_remains_readable_but_not_editable(
    inventory_scenario, inventory_api_client, db_session,
):
    s = inventory_scenario
    s.contract.lifecycle_status = ContractStatus.CANCELLED
    db_session.commit()
    client, headers_for = inventory_api_client
    headers = headers_for(s.owner)
    path = _path(s)
    assert client.get(path, headers=headers).json()["can_edit"] is False
    assert client.delete(f"{path}/rooms/{s.room.id}", headers=headers, params={
        "expected_revision": 1,
    }).status_code == 409


def test_stale_revision_returns_safe_conflict(inventory_scenario, inventory_api_client):
    s = inventory_scenario
    client, headers_for = inventory_api_client
    headers = headers_for(s.owner)
    path = _path(s)
    response = client.patch(f"{path}/rooms/{s.room.id}", headers=headers, json={
        "expected_revision": 1, "name": "Гостиная",
    })
    assert response.status_code == 200
    before = client.get(path, headers=headers).json()
    response = client.patch(f"{path}/items/{s.item.id}", headers=headers, json={
        "expected_revision": 1, "name": "Не менять",
    })
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "INVENTORY_REVISION_CONFLICT"
    assert response.json()["error"]["details"] == {"current_revision": 2}
    assert client.get(path, headers=headers).json() == before


@pytest.mark.parametrize("body", [
    {"name": "Стол"}, {"expected_revision": True, "name": "Стол"},
    {"expected_revision": 1, "room_id": ITEM_ID}, {"expected_revision": 1},
    {"expected_revision": 1, "condition": "UNKNOWN"},
    {"expected_revision": 1, "description": "a\x00b"},
])
def test_invalid_patch_is_normalized_and_unchanged(inventory_scenario, inventory_api_client, body):
    s = inventory_scenario
    client, headers_for = inventory_api_client
    headers = headers_for(s.owner)
    path = _path(s)
    before = client.get(path, headers=headers).json()
    response = client.patch(f"{path}/items/{s.item.id}", headers=headers, json=body)
    assert response.status_code == 422 and response.json()["error"]["code"] == "VALIDATION_ERROR"
    assert client.get(path, headers=headers).json() == before


@pytest.mark.parametrize("revision", [None, "0", "-1", "abc", "1.5", "9223372036854775808"])
def test_delete_requires_valid_query_revision(inventory_scenario, inventory_api_client, revision):
    s = inventory_scenario
    client, headers_for = inventory_api_client
    params = {} if revision is None else {"expected_revision": revision}
    response = client.delete(f"{_path(s)}/items/{s.item.id}", headers=headers_for(s.owner),
                             params=params)
    assert response.status_code == 422 and s.inventory.revision == 1


def test_order_error_does_not_disclose_foreign_ids(inventory_scenario, inventory_api_client):
    s = inventory_scenario
    client, headers_for = inventory_api_client
    headers = headers_for(s.owner)
    path = _path(s) + "/rooms/order"
    responses = [client.put(path, headers=headers, json={
        "expected_revision": 1, "ordered_ids": [str(s.room.id), str(room_id)],
    }) for room_id in (s.foreign_room.id, uuid4())]
    assert responses[0].status_code == responses[1].status_code == 422
    assert responses[0].json() == responses[1].json()
    assert s.inventory.revision == 1


def test_expired_token_and_deactivated_user(inventory_scenario, inventory_api_client, db_session):
    s = inventory_scenario
    client, headers_for = inventory_api_client
    expired = headers_for(s.owner, now=datetime.now(UTC) - timedelta(hours=1))
    assert client.get(_path(s), headers=expired).status_code == 401
    headers = headers_for(s.owner)
    s.owner.deactivated_at = datetime.now(UTC)
    db_session.commit()
    response = client.get(_path(s), headers=headers)
    assert response.status_code == 401 and response.headers["WWW-Authenticate"] == "Bearer"


def test_database_failure_uses_safe_error(monkeypatch):
    from app.modules.inventory import service
    from app.modules.users.models import User

    def fail(*args):
        raise OperationalError("секрет", {}, Exception("секрет"))

    monkeypatch.setattr(service, "get_inventory", fail)
    app = create_app()
    app.dependency_overrides[get_current_user] = lambda: User(id=uuid4())
    app.dependency_overrides[get_db] = lambda: None
    with TestClient(app) as client:
        response = client.get(ROOT.format(contract_id=uuid4()))
    assert response.status_code == 503
    assert response.json()["error"]["code"] == "SERVICE_UNAVAILABLE"
    assert "секрет" not in response.text


def test_openapi_inventory_routes_and_errors():
    schema = create_app().openapi()
    expected = {
        "": {"get"}, "/rooms": {"post"}, "/rooms/order": {"put"},
        "/rooms/{room_id}": {"get", "patch", "delete"},
        "/rooms/{room_id}/items": {"post"}, "/rooms/{room_id}/items/order": {"put"},
        "/items/{item_id}": {"get", "patch", "delete"},
    }
    paths = {
        path[len(ROOT):]: methods for path, methods in schema["paths"].items()
        if path.startswith(ROOT) and any("inventory" in op["tags"] for op in methods.values())
    }
    assert set(paths) == set(expected)
    for suffix, methods in paths.items():
        assert set(methods) == expected[suffix]
        for method, operation in methods.items():
            assert operation["security"] == [{"HTTPBearer": []}]
            for code in ("401", "403", "404", "422", "503"):
                content = operation["responses"][code]["content"]
                response_schema = content["application/json"]["schema"]
                assert response_schema["$ref"].endswith("/InventoryApiError")
            if method != "get":
                assert "409" in operation["responses"]
    delete = paths["/items/{item_id}"]["delete"]
    assert "requestBody" not in delete
    assert any(p["name"] == "expected_revision" and p["required"] for p in delete["parameters"])


@pytest.mark.parametrize("operation", [
    "add_room", "update_room", "delete_room", "order_rooms", "add_item", "update_item",
    "delete_item", "order_items",
])
def test_every_write_requires_matching_revision(
    inventory_scenario, inventory_api_client, operation,
):
    s = inventory_scenario
    client, headers_for = inventory_api_client
    path = _path(s)
    room, item = f"{path}/rooms/{s.room.id}", f"{path}/items/{s.item.id}"
    headers = headers_for(s.owner)
    commands = {
        "add_room": ("POST", path + "/rooms", {"name": "Тест"}),
        "update_room": ("PATCH", room, {"name": "Тест"}),
        "delete_room": ("DELETE", room, None),
        "order_rooms": ("PUT", path + "/rooms/order", {"ordered_ids": [
            str(s.room.id), str(s.other_room.id),
        ]}),
        "add_item": ("POST", room + "/items", {"name": "Тест"}),
        "update_item": ("PATCH", item, {"name": "Тест"}),
        "delete_item": ("DELETE", item, None),
        "order_items": ("PUT", room + "/items/order", {"ordered_ids": [str(s.item.id)]}),
    }
    method, url, data = commands[operation]
    before = client.get(path, headers=headers).json()
    if method == "DELETE":
        response = client.delete(url, headers=headers, params={"expected_revision": 2})
    else:
        response = client.request(method, url, headers=headers, json={
            **data, "expected_revision": 2,
        })
    assert response.status_code == 409
    assert response.json()["error"]["details"] == {"current_revision": 1}
    assert client.get(path, headers=headers).json() == before
