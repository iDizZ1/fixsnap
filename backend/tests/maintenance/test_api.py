from uuid import uuid4

from sqlalchemy import select

from app.db.base import Base
from tests.media.helpers import jpeg
from tests.reviews.helpers import upload_form


def test_routes_and_signed_inventory(active, db_session, media_client, storage):
    db = db_session
    client, headers = media_client
    owner, tenant, stranger = map(headers, (active.owner, active.tenant, active.outsider))
    base = f"/api/v1/contracts/{active.contract.id}/maintenance"
    root = base + "/requests"
    item_id = str(active.item.id)
    tables = [Base.metadata.tables[name] for name in (
        "inventories", "inventory_rooms", "inventory_items", "media_files",
        "review_evidence_files", "item_reviews", "act_revisions", "act_signatures",
    )]

    def snapshot():
        return [db.execute(select(t).order_by(t.c.id)).all() for t in tables]

    original = snapshot()
    paths = client.get("/openapi.json").json()["paths"]
    routes = [v for k, v in paths.items() if "/maintenance" in k]
    assert sum(map(len, routes)) == 17
    assert any("multipart/form-data" in str(route) for route in routes)
    assert client.get(root).status_code == 401
    assert client.get(root, headers=stranger).status_code == 404
    body = {"inventory_item_id": item_id, "description": "Приватный текст"}
    assert client.post(root, headers=owner, json=body).status_code == 403
    draft = client.post(root, headers=tenant, json=body)
    assert draft.status_code == 201, draft.text
    q = root + "/" + draft.json()["id"]
    assert client.get(q, headers=owner).status_code == 404
    assert client.get(root, headers=owner).json()["total"] == 0
    inbox = "/api/v1/notifications/"
    assert all(not n["event_type"].startswith("MAINTENANCE") for n in
               client.get(inbox, headers=owner).json()["items"])
    patch = {"description": "Не работает", "expected_version": 1}
    assert client.patch(q, headers=tenant, json=patch).json()["version"] == 2
    error = client.patch(q, headers=tenant, json=patch)
    assert error.status_code == 409 and error.json()["error"]["details"]["current_version"] == 2

    def photo(version, phase, actor):
        form = dict(client_upload_id=str(uuid4()), source="GALLERY", phase=phase,
                    expected_version=str(version))
        response = upload_form(client, q + "/photos", actor, form)
        assert response.status_code == 201, response.text
        assert response.json()["request_version"] == version + 1
        assert "storage_key" not in response.text
        return response.json()["photo"]["id"]

    removed = photo(2, "BEFORE", tenant)
    remove = q + "/photos/" + removed + "?expected_version=3"
    assert client.delete(remove, headers=tenant).status_code == 200
    assert client.delete(remove, headers=tenant).status_code == 404
    media = photo(4, "BEFORE", tenant)
    url = f"/api/v1/maintenance-photos/{media}/content"
    opened = len(storage.opened_streams)
    assert client.get(url, headers=owner).status_code == 404
    assert len(storage.opened_streams) == opened

    def command(path, actor, version, **fields):
        response = client.post(q + "/" + path, headers=actor,
                               json={"expected_version": version, **fields})
        assert response.status_code == 200, response.text
        assert response.json()["version"] == version + 1
        return response.json()["status"]

    assert command("submit", tenant, 5, repair_option="NOTIFY_OWNER") == "OPEN"
    content = client.get(url, headers=owner)
    assert content.content == jpeg() and content.headers["content-type"] == "image/jpeg"
    assert content.headers["cache-control"] == "private, no-store"
    assert content.headers["x-content-type-options"] == "nosniff"
    assert storage.opened_streams[-1].closed
    assert command("respond", owner, 6, owner_response="NOT_MY_CASE", comment="Отказ") == "OPEN"
    command("comments", tenant, 7, comment="Уточнение")
    owner_notices = client.get(inbox, headers=owner).json()["items"]
    tenant_notices = client.get(inbox, headers=tenant).json()["items"]
    [published] = [n for n in owner_notices if n["event_type"] == "MAINTENANCE_PUBLISHED"]
    [answer] = [n for n in tenant_notices if n["event_type"] == "MAINTENANCE_ANSWERED"]
    assert published["target"]["path"] == answer["target"]["path"] == q
    assert "Отказ" not in answer["message"]
    assert command("repair-option", tenant, 8, repair_option="SELF_REPAIR") == "IN_PROGRESS"
    photo(9, "AFTER", owner)
    assert command("resolve", owner, 10, result_kind="REPAIRED", result_condition="GOOD",
                   resolution_text="Исправно") == "RESOLVED"
    assert command("close", tenant, 11) == "CLOSED"
    for path in (q + "/events", base + "/history"):
        response = client.get(path, headers=owner)
        assert response.json()["total"] == 7
        assert response.json()["items"][0]["event_type"] == "SUBMITTED"
        assert "Приватный" not in response.text and removed not in response.text
    assert client.get(base + f"/items/{item_id}/history", headers=owner).json()["total"] == 2
    page = client.get(root + "?status=CLOSED&is_urgent=false&limit=1", headers=owner).json()
    assert page["total"] == 1 and page["items"][0]["version"] == 12
    assert client.get(root + "?status=DRAFT", headers=owner).json()["total"] == 0
    another = client.post(root, headers=tenant, json=body).json()["id"]
    assert client.delete(root + "/" + another + "?expected_version=1",
                         headers=tenant).json()["status"] == "CANCELLED"
    assert snapshot() == original
