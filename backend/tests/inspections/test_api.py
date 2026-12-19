from uuid import uuid4

from sqlalchemy import select

from app.db.base import Base
from app.modules.acts.security import snapshot_digest
from tests.media.helpers import jpeg
from tests.reviews.helpers import upload_form


def test_all_routes(active, db_session, media_client):
    client, headers = media_client
    owner, tenant, outsider = map(headers, (active.owner, active.tenant, active.outsider))
    contract = f"/api/v1/contracts/{active.contract.id}"
    base = contract + "/inspections"
    tables = [Base.metadata.tables[t] for t in (
        "inventories", "inventory_items", "inventory_rooms", "media_files",
        "item_reviews", "review_evidence_files", "act_revisions", "act_signatures",
    )]

    def snapshot():
        return [db_session.execute(select(t).order_by(t.c.id)).all() for t in tables]

    before = snapshot()
    paths = client.get("/openapi.json").json()["paths"]
    assert sum(len(v) for k, v in paths.items() if "/inspection" in k) == 16
    assert client.get(base).status_code == 401
    assert client.get(base, headers=outsider).status_code == 404
    body = {"room_ids": [str(active.room.id)]}
    assert client.post(base, headers=tenant, json=body).status_code == 403
    response = client.post(base, headers=owner, json=body)
    assert response.status_code == 201, response.text
    url = base + "/" + response.json()["id"]
    notices = client.get("/api/v1/notifications/", headers=tenant).json()["items"]
    requested = [notice for notice in notices if notice["event_type"] == "INSPECTION_REQUESTED"]
    assert len(requested) == 1 and requested[0]["target"]["path"] == url
    assert client.get(base, headers=tenant).json()["total"] == 1
    assert client.get(url, headers=tenant).json()["allowed_actions"] == ["START"]
    assert client.get(url + "/comparison", headers=owner).status_code == 409
    assert client.get(url + "/report", headers=owner).status_code == 409
    version = 1

    def change(path, actor, **kwargs):
        nonlocal version
        method = client.put if path.endswith("assessment") else client.post
        r = method(url + path, headers=actor, json=dict(expected_version=version, **kwargs))
        assert r.status_code == 200, r.text
        version += 1
        assert r.json()["inspection_version"] == version
        return r.json()

    change("/start", tenant)
    tasks = client.get(url + "/tasks", headers=tenant).json()["items"]
    room, item = tasks
    assert room["baseline_photo"]["kind"] == "ORIGINAL" and item["kind"] == "NO_BASELINE"
    room_path = "/tasks/" + room["task_id"]
    item_path = "/tasks/" + item["task_id"]

    def upload(path):
        nonlocal version
        form = dict(client_upload_id=str(uuid4()), source="CAMERA", expected_version=str(version))
        response = upload_form(client, url + path + "/photos", tenant, form)
        assert response.status_code == 201, response.text
        version += 1
        return response.json()["photo"]

    old = upload(room_path)
    assert client.get(old["content_path"], headers=owner).status_code == 404
    assert old["id"] not in client.get(url + room_path, headers=owner).text
    deleted = client.delete(url + room_path + "/photos/" + old["id"], headers=tenant,
                            params={"expected_version": version})
    assert deleted.status_code == 200
    version += 1
    first, second = upload(room_path), upload(item_path)
    change("/submit", tenant)
    response = client.get(first["content_path"], headers=owner)
    assert response.content == jpeg() and response.headers["cache-control"] == "private, no-store"
    change("/retake", owner, task_ids=[room["task_id"]], reason="Темно")
    replacement = upload(room_path)
    change("/submit", tenant)
    assert client.get(url + room_path, headers=owner).json()["history"][0]["photo"] == first
    change(room_path + "/assessment", owner, comparison_status="NO_CHANGE",
           photo_id=replacement["id"], findings=[])
    change(item_path + "/assessment", owner, comparison_status="CURRENT_ONLY",
           note="Виден износ", photo_id=second["id"], findings=[])
    assert client.get(url + "/comparison", headers=tenant).json()["total"] == 2
    change("/complete", owner, observations=[dict(item_id=item["item_id"], note="Износ",
                                                 condition="WORN", photo_ids=[second["id"]])])
    report = client.get(url + "/report", headers=tenant)
    assert report.status_code == 200
    assert snapshot_digest(report.json()["report_snapshot"]) == report.json()["report_sha256"]
    assert all(key not in report.text for key in ("storage_key", "latitude", "phone_e164"))
    history = contract + "/maintenance/items/" + item["item_id"] + "/history"
    assert client.get(history, headers=owner).json()["items"][0]["kind"] == "INSPECTION_RESULT"
    url = base + "/" + client.post(base, headers=owner, json=body).json()["id"]
    version = 1
    assert change("/cancel", owner, reason="Отмена")["status"] == "CANCELLED"
    assert snapshot() == before
