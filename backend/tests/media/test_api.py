from datetime import UTC, datetime, timedelta
from hashlib import sha256
from uuid import uuid4

import pytest
from sqlalchemy import update

from app.integrations.storage.config import get_storage_settings
from app.main import create_app
from app.modules.auth.models import AuthSession
from app.modules.inventory.enums import InventoryStatus
from app.modules.inventory.models import Inventory
from app.modules.media import service
from app.modules.media.enums import TargetKind
from app.modules.media.repository import Target
from app.modules.users.models import User
from tests.media.helpers import BASE, inventory_path, jpeg, target_path


def _form(*, client_id=None, revision=1, **extra):
    return {
        "client_upload_id": str(client_id or uuid4()), "expected_revision": str(revision),
        "source": "CAMERA", **extra,
    }


def _post(client, headers, target, form=None, *, data=None, mime="image/jpeg"):
    return client.post(
        target_path(target), headers=headers, data=form or _form(),
        files={"file": ("private-name.jpg", data if data is not None else jpeg(), mime)},
    )


def _error(response, status, code):
    assert response.status_code == status, response.text
    assert response.json()["error"]["code"] == code
    assert response.headers["cache-control"] == "private, no-store"


@pytest.mark.parametrize("kind", list(TargetKind))
def test_photo_lifecycle_and_original_bytes(media_client, scenario, photo_targets, storage, kind):
    client, headers_for = media_client
    headers = headers_for(scenario.owner)
    target = photo_targets[kind]
    data = jpeg()
    form = _form(
        angle_key="фасад", captured_at="2026-12-08T07:00:00+03:00",
        latitude="55.75", longitude="37.62",
    )
    response = _post(client, headers, target, form, data=data, mime="application/octet-stream")
    assert response.status_code == 201, response.text
    assert response.headers["cache-control"] == "private, no-store"
    upload = response.json()
    assert upload["inventory_revision"] == 2
    photo = upload["photo"]
    assert photo["sha256"] == sha256(data).hexdigest()
    assert photo["content_type"] == "image/jpeg"
    assert photo["size_bytes"] == len(data)
    assert (photo["width"], photo["height"]) == (20, 10)
    assert photo["captured_at"] == "2026-12-08T04:00:00Z"
    assert photo["received_at"].endswith("Z")
    assert photo["angle_key"] == "фасад"
    assert photo["inventory_room_id"] == (str(target.id) if kind == TargetKind.ROOM else None)
    assert photo["inventory_item_id"] == (str(target.id) if kind == TargetKind.ITEM else None)
    assert set(photo).isdisjoint({"storage_key", "latitude", "longitude", "client_upload_id"})
    assert "private-name" not in response.text

    collection = target_path(target)
    listing = client.get(collection, headers=headers)
    assert listing.headers["cache-control"] == "private, no-store"
    assert listing.json() == {
        "items": [photo], "total": 1, "limit": 20, "offset": 0, "inventory_revision": 2,
    }
    empty_page = client.get(collection, params={"limit": 1, "offset": 5}, headers=headers)
    assert empty_page.json() == {
        "items": [], "total": 1, "limit": 1, "offset": 5, "inventory_revision": 2,
    }
    path = f"{BASE}/media/{photo['id']}"
    detail = client.get(path, headers=headers)
    assert detail.json() == photo
    assert detail.headers["cache-control"] == "private, no-store"
    content = client.get(f"{path}/content", headers=headers)
    assert content.status_code == 200
    assert content.content == data
    assert content.headers["content-type"] == "image/jpeg"
    assert int(content.headers["content-length"]) == len(data)
    filename = f'photo-{photo["id"]}.jpg'
    assert content.headers["content-disposition"] == f'attachment; filename="{filename}"'
    assert content.headers["x-content-type-options"] == "nosniff"
    assert content.headers["cache-control"] == "private, no-store"
    assert storage.opened_streams[-1].closed

    stale = client.delete(path, headers=headers, params={"expected_revision": 1})
    _error(stale, 409, "INVENTORY_REVISION_CONFLICT")
    assert stale.json()["error"]["details"] == {"current_revision": 2}
    deleted = client.delete(path, headers=headers, params={"expected_revision": 2})
    assert deleted.json() == {"id": photo["id"], "inventory_revision": 3}
    assert storage.exists(storage.put_keys[0])
    _error(client.get(path, headers=headers), 404, "NOT_FOUND")
    _error(client.get(f"{path}/content", headers=headers), 404, "NOT_FOUND")
    _error(client.delete(path, headers=headers, params={"expected_revision": 3}), 404, "NOT_FOUND")
    _error(_post(client, headers, target, form, data=data), 409, "MEDIA_UPLOAD_CONFLICT")


@pytest.mark.parametrize("transition", [InventoryStatus.IN_REVIEW, InventoryStatus.LOCKED])
def test_ready_retry_uses_read_access_and_original_revision(
    media_client, scenario, photo_targets, db_session, storage, transition,
):
    client, headers_for = media_client
    owner = headers_for(scenario.owner)
    tenant = headers_for(scenario.tenant)
    target = photo_targets[TargetKind.ITEM]
    form = _form(captured_at="2026-12-08T07:00:00+03:00")
    first = _post(client, owner, target, form)
    assert first.status_code == 201, first.text
    other = _post(client, owner, target, _form(revision=2))
    assert other.status_code == 201, other.text
    # Имитация будущего сервиса фиксации, с той же корневой блокировкой.
    inventory = db_session.get(Inventory, scenario.inventory.id, with_for_update=True)
    inventory.status = transition
    if transition == InventoryStatus.LOCKED:
        inventory.locked_at = datetime.now(UTC)
    db_session.commit()

    retry = _post(client, owner, target, form | {"captured_at": "2026-12-08T04:00:00Z"})
    assert retry.status_code == 201
    assert retry.json() == first.json()
    assert len(storage.put_keys) == 2
    _error(_post(client, owner, target, form, data=jpeg("red")), 409, "MEDIA_UPLOAD_CONFLICT")
    _error(_post(client, owner, target, form | {"expected_revision": "3"}),
           409, "MEDIA_UPLOAD_CONFLICT")
    _error(_post(client, owner, target, _form(revision=3)), 409, "INVALID_STATE")
    _error(_post(client, tenant, target, form), 403, "PERMISSION_DENIED")
    path = f"{BASE}/media/{first.json()['photo']['id']}"
    denied_delete = client.delete(path, headers=owner, params={"expected_revision": 3})
    _error(denied_delete, 409, "INVALID_STATE")
    assert client.get(path, headers=tenant).status_code == 200
    assert client.get(f"{path}/content", headers=tenant).status_code == 200
    assert client.get(target_path(target), headers=tenant).json()["inventory_revision"] == 3


def test_authorization_before_body_or_storage(media_client, scenario, photo_targets, storage,
                                             db_session, monkeypatch):
    client, headers_for = media_client
    target = photo_targets[TargetKind.ROOM]
    tenant = headers_for(scenario.tenant)
    outsider = headers_for(scenario.outsider)
    expired = headers_for(scenario.owner, now=datetime.now(UTC) - timedelta(days=1))
    owner = headers_for(scenario.owner)
    foreign = Target(scenario.contract.id, TargetKind.ROOM, scenario.foreign_room.id)

    def reject_decode(*args, **kwargs):
        pytest.fail("Некорректный доступ дошёл до декодирования")

    monkeypatch.setattr(service, "prepare_image", reject_decode)
    unauth = _post(client, {}, target)
    _error(unauth, 401, "UNAUTHORIZED")
    assert unauth.headers["www-authenticate"] == "Bearer"
    _error(_post(client, expired, target), 401, "UNAUTHORIZED")
    _error(_post(client, tenant, target), 403, "PERMISSION_DENIED")
    _error(_post(client, outsider, target), 404, "NOT_FOUND")
    _error(_post(client, owner, foreign), 404, "NOT_FOUND")
    _error(client.get(target_path(foreign), headers=owner), 404, "NOT_FOUND")

    db_session.execute(update(AuthSession).where(AuthSession.user_id == scenario.owner.id).values(
        revoked_at=datetime.now(UTC),
    ))
    db_session.commit()
    _error(_post(client, owner, target), 401, "UNAUTHORIZED")

    owner = headers_for(scenario.owner)
    db_session.get(User, scenario.owner.id).deactivated_at = datetime.now(UTC)
    db_session.commit()
    _error(_post(client, owner, target), 401, "UNAUTHORIZED")
    assert not storage.put_keys


@pytest.mark.parametrize("kind", list(TargetKind))
def test_inventory_delete_guard(media_client, scenario, photo_targets, kind):
    client, headers_for = media_client
    headers = headers_for(scenario.owner)
    target = photo_targets[kind]
    uploaded = _post(client, headers, target)
    assert uploaded.status_code == 201, uploaded.text
    root = inventory_path(scenario.contract.id)
    room = f"{root}/rooms/{scenario.room.id}"
    item = f"{root}/items/{scenario.item.id}"

    blocked_paths = [room, item] if kind == TargetKind.ITEM else [room]
    for path in blocked_paths:
        response = client.delete(path, headers=headers, params={"expected_revision": 2})
        assert response.status_code == 409, response.text
        assert response.json()["error"]["code"] == "MEDIA_TARGET_HAS_PHOTOS"
    assert client.get(root, headers=headers).json()["revision"] == 2
    assert client.get(item, headers=headers).status_code == 200
    media_id = uploaded.json()["photo"]["id"]
    assert client.delete(
        f"{BASE}/media/{media_id}", headers=headers, params={"expected_revision": 2},
    ).status_code == 200

    deleted = client.delete(blocked_paths[-1], headers=headers, params={"expected_revision": 3})
    assert deleted.status_code == 200, deleted.text
    assert deleted.json()["inventory_revision"] == 4
    assert client.get(item, headers=headers).status_code == 404


@pytest.mark.parametrize(("mime", "data", "status", "code"), [
    ("application/pdf", b"bytes", 415, "MEDIA_UNSUPPORTED_TYPE"),
    ("image/jpeg", b"invalid", 422, "VALIDATION_ERROR"),
    ("image/png", None, 422, "VALIDATION_ERROR"),
])
def test_mime_and_invalid_photo(media_client, scenario, photo_targets, storage,
                                mime, data, status, code):
    client, headers_for = media_client
    target = photo_targets[TargetKind.ROOM]
    _error(_post(client, headers_for(scenario.owner), target, data=data, mime=mime), status, code)
    assert not storage.put_keys


def test_multipart_rejects_extra_parts_limits_and_truncated_body(
    media_client, scenario, photo_targets, storage, monkeypatch,
):
    client, headers_for = media_client
    headers = headers_for(scenario.owner)
    target = photo_targets[TargetKind.ROOM]
    path = target_path(target)
    valid_file = ("file", ("a.jpg", jpeg(), "image/jpeg"))
    for extras in [
        [valid_file, valid_file],
        [valid_file, ("extra", ("a.jpg", jpeg(), "image/jpeg"))],
        [valid_file, ("storage_key", (None, "a.jpg"))],
        [valid_file, ("source", (None, "CAMERA"))],
    ]:
        _error(client.post(path, headers=headers, data=_form(), files=extras),
               422, "VALIDATION_ERROR")
    _error(_post(client, headers, target, _form(angle_key="a" * 1025)),
           413, "MEDIA_FILE_TOO_LARGE")

    monkeypatch.setenv("STORAGE_IMAGE_MAX_BYTES", "512")
    get_storage_settings.cache_clear()
    _error(_post(client, headers, target), 413, "MEDIA_FILE_TOO_LARGE")
    protocol_headers = headers | {"Content-Type": "multipart/form-data; boundary=example"}
    first_chunk = b'--example\r\nContent-Disposition: form-data; name="source"\r\n\r\nCAMERA'
    oversized = client.post(
        path, headers=protocol_headers, content=iter([first_chunk, b"x" * (70 * 1024)]),
    )
    assert "content-length" not in oversized.request.headers
    _error(oversized, 413, "MEDIA_FILE_TOO_LARGE")
    too_large = client.post(path, headers=protocol_headers | {"Content-Length": "999999"},
                            content=b"")
    _error(too_large, 413, "MEDIA_FILE_TOO_LARGE")
    _error(client.post(path, headers=protocol_headers, content=first_chunk),
           422, "VALIDATION_ERROR")
    assert not storage.put_keys


def test_same_client_id_is_independent_for_each_actor(media_client, scenario, photo_targets):
    client, headers_for = media_client
    owner = headers_for(scenario.owner)
    foreign_owner = headers_for(scenario.outsider)
    target = photo_targets[TargetKind.ROOM]
    other_target = Target(scenario.contract.id, TargetKind.ITEM, scenario.item.id)
    foreign_target = Target(
        scenario.foreign_contract.id, TargetKind.ROOM, scenario.foreign_room.id,
    )
    form = _form()
    first = _post(client, owner, target, form)
    assert first.status_code == 201, first.text
    _error(_post(client, owner, other_target, form), 409, "MEDIA_UPLOAD_CONFLICT")
    _error(_post(client, owner, target, form | {"source": "GALLERY"}), 409, "MEDIA_UPLOAD_CONFLICT")
    second = _post(client, foreign_owner, foreign_target, form)
    assert second.status_code == 201, second.text
    assert first.json()["photo"]["id"] != second.json()["photo"]["id"]


def test_pagination_and_missing_ready_storage(media_client, scenario, photo_targets, storage):
    client, headers_for = media_client
    headers = headers_for(scenario.owner)
    target = photo_targets[TargetKind.ROOM]
    path = target_path(target)
    for query in ({"limit": 0}, {"limit": 101}, {"offset": -1}):
        _error(client.get(path, headers=headers, params=query), 422, "VALIDATION_ERROR")
    first = _post(client, headers, target)
    second = _post(client, headers, target, _form(revision=2))
    assert first.status_code == second.status_code == 201, (first.text, second.text)
    expected = second.json()["photo"]
    response = client.get(path, params={"limit": 1, "offset": 1}, headers=headers)
    assert response.json() == {
        "items": [expected], "total": 2, "limit": 1, "offset": 1, "inventory_revision": 3,
    }
    storage.delete(storage.put_keys[-1])
    _error(client.get(f"{BASE}/media/{expected['id']}/content", headers=headers),
           503, "SERVICE_UNAVAILABLE")


def test_openapi_has_media_paths_and_wire_contract():
    paths = create_app().openapi()["paths"]
    media_paths = {path: methods for path, methods in paths.items()
                   if path.startswith(f"{BASE}/media/") or path.endswith("/photos")}
    # Новый маршрут заявок имеет отдельную версию и обязательную фазу.
    checkout = media_paths.pop(BASE + "/contracts/{contract_id}/checkout/tasks/{task_id}/photos")
    assert set(checkout) == {"post"}
    inspection = media_paths.pop(
        BASE + "/contracts/{contract_id}/inspections/{inspection_id}/tasks/{task_id}/photos",
    )
    assert set(inspection) == {"post"}
    form = inspection["post"]["requestBody"]["content"]["multipart/form-data"]["schema"]
    assert set(form["required"]) == {"file", "client_upload_id", "expected_version", "source"}
    assert not form["additionalProperties"]
    maintenance = media_paths.pop(
        BASE + "/contracts/{contract_id}/maintenance/requests/{request_id}/photos",
    )
    assert set(maintenance) == {"post"}
    operation = maintenance["post"]
    assert operation["security"] == [{"HTTPBearer": []}]
    schema = operation["requestBody"]["content"]["multipart/form-data"]["schema"]
    assert set(schema["required"]) == {
        "file", "client_upload_id", "expected_version", "phase", "source",
    }
    assert not schema["additionalProperties"]
    assert set(media_paths) == {
        BASE + "/contracts/{contract_id}/inventory/rooms/{room_id}/photos",
        BASE + "/contracts/{contract_id}/inventory/items/{item_id}/photos",
        BASE + "/media/{media_id}", BASE + "/media/{media_id}/content",
    }
    assert sum(len(methods) for methods in media_paths.values()) == 7
    for path, methods in media_paths.items():
        for operation in methods.values():
            assert operation["security"] == [{"HTTPBearer": []}]
        if path.endswith("/photos"):
            post = methods["post"]
            form = post["requestBody"]["content"]["multipart/form-data"]["schema"]
            assert form["properties"]["file"] == {"type": "string", "format": "binary"}
            assert set(form["required"]) == {
                "file", "client_upload_id", "expected_revision", "source",
            }
            assert not form["additionalProperties"]
            assert set(post["responses"]) >= {"201", "409", "413", "415", "422", "503"}
        if path.endswith("/content"):
            assert set(methods["get"]["responses"]["200"]["content"]) == {
                "image/jpeg", "image/png", "image/webp",
            }
