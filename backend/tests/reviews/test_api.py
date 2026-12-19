from datetime import UTC, datetime
from hashlib import sha256
from json import dumps
from uuid import UUID, uuid4

import pytest
from sqlalchemy import select

from app.modules.inventory.enums import InventoryStatus
from app.modules.inventory.models import InventoryItem
from app.modules.media.enums import UploadState
from app.modules.media.models import MediaUpload
from app.modules.reviews import service
from app.modules.reviews.models import ItemReview, ReviewEvidence
from tests.media.helpers import inventory_path, jpeg
from tests.reviews.helpers import form, upload_form


def _ids(scenario):
    return (
        inventory_path(scenario.contract.id), str(scenario.item.id), str(scenario.other_item.id),
        str(scenario.other_room.id), str(scenario.room.id),
    )


def test_full_approval_and_history(db_session, scenario, ready, media_client, storage):
    client, headers_for = media_client
    inv, item, other, other_room, room = _ids(scenario)
    owner, tenant, outsider = (
        headers_for(scenario.owner), headers_for(scenario.tenant), headers_for(scenario.outsider),
    )
    review = inv + "/review"
    assert client.get(review).status_code == 401
    assert client.get(review, headers=outsider).status_code == 404
    assert client.get(review, headers=tenant).status_code == 403
    response = client.get(review, headers=owner)
    assert response.headers["cache-control"] == "private, no-store"
    assert service.read_current(db_session, scenario.owner.id, scenario.contract.id).can_submit
    assert response.status_code == 200, response.text
    assert response.json()["can_submit"]
    response = client.post(review + "/submit", headers=owner, json={"expected_revision": ready})
    assert response.status_code == 201, response.text
    review_id = response.json()["review_id"]
    revision = ready + 1
    assert response.json()["inventory_revision"] == revision

    def body(**fields):
        return {"review_id": review_id, "expected_revision": revision, **fields}

    pending = client.get(review, headers=tenant).json()
    assert pending["progress"]["pending"] == 2 and not pending["review_ready"]
    assert {room["room_id"] for room in pending["rooms"]} == {other_room, room}
    denied = client.post(f"{review}/items/{other}/confirm", headers=owner, json=body())
    assert denied.status_code == 403
    wrong_item = client.post(
        f"{review}/items/{scenario.foreign_item.id}/confirm", headers=tenant, json=body(),
    )
    assert wrong_item.status_code == 404
    assert wrong_item.headers["cache-control"] == "private, no-store"
    response = client.post(f"{review}/items/{other}/confirm", headers=tenant, json=body())
    assert response.status_code == 200, response.text
    revision += 1
    repeat = client.post(f"{review}/items/{other}/confirm", headers=tenant, json=body())
    assert repeat.json()["error"]["code"] == "REVIEW_ITEM_ALREADY_DECIDED"

    data = form(review_id, revision, comment="Царапина", proposed_changes=dumps({
        "condition": "DAMAGED", "description": "След на столешнице",
    }))
    dispute_url = f"{review}/items/{item}/dispute"
    disputed = upload_form(client, dispute_url, tenant, data)
    assert disputed.status_code == 201, disputed.text
    revision += 1
    result = disputed.json()
    photo = result["evidence"]
    assert result["inventory_revision"] == revision
    assert photo["sha256"] == sha256(jpeg()).hexdigest()
    assert "storage_key" not in photo and "latitude" not in photo
    assert db_session.get(InventoryItem, UUID(item)).condition == "GOOD"
    content_url = f"/api/v1/review-evidence/{photo['id']}/content"
    content = client.get(content_url, headers=owner)
    assert content.status_code == 200 and content.content == jpeg()
    assert content.headers["content-length"] == str(len(jpeg()))
    assert content.headers["x-content-type-options"] == "nosniff"
    assert storage.opened_streams[-1].closed
    assert client.get(content_url, headers=outsider).status_code == 404
    assert client.delete(f"/api/v1/media/{photo['id']}", headers=owner,
                         params={"expected_revision": revision}).status_code == 404
    mass = client.post(f"{review}/rooms/{room}/confirm", headers=tenant, json=body())
    assert mass.json()["error"]["code"] == "REVIEW_ROOM_HAS_DISPUTES"

    resolve_url = f"{review}/items/{item}/resolve"
    accepted = client.post(resolve_url, headers=owner, json=body(decision="ACCEPT_CHANGE"))
    assert accepted.status_code == 200, accepted.text
    revision += 1
    assert accepted.json()["item"]["baseline"]["condition"] == "GOOD"
    assert accepted.json()["item"]["result"]["condition"] == "DAMAGED"
    assert db_session.get(InventoryItem, UUID(item)).condition == "DAMAGED"
    assert upload_form(client, dispute_url, tenant, data).json() == result
    conflict = upload_form(client, dispute_url, tenant, {**data, "comment": "Другой текст"})
    assert conflict.json()["error"]["code"] == "MEDIA_UPLOAD_CONFLICT"

    added = upload_form(client, f"{review}/rooms/{room}/items", tenant, form(
        review_id, revision, condition="EXCELLENT", name="Лампа",
    ))
    assert added.status_code == 201, added.text
    notices = client.get("/api/v1/notifications/", headers=owner).json()["items"]
    assert [notice["event_type"] for notice in notices] == ["REVIEW_RESPONSE_REQUIRED"] * 2
    assert all(notice["target"]["object_id"] == review_id for notice in notices)
    revision += 1
    addition = added.json()
    added_id = addition["item_id"]
    added_item = db_session.get(InventoryItem, UUID(added_id))
    assert added_item.sort_order == 1 and added_item.created_by_user_id == scenario.tenant.id
    kept = client.post(f"{review}/items/{added_id}/resolve", headers=owner, json=body(
        decision="KEEP_AS_IS", comment="Предмет принадлежит арендатору",
    ))
    assert kept.status_code == 200, kept.text
    revision += 1
    assert kept.json()["item"]["origin"] == "TENANT_ADDITION"
    assert kept.json()["item"]["review_status"] == "DISAGREEMENT"
    progress = client.get(review, headers=owner).json()
    assert progress["review_ready"] and progress["progress"]["resolved"] == 3
    contract_url = inv.removesuffix("/inventory")
    card = client.get(contract_url, headers=owner).json()
    assert card["display_status"] == "READY_FOR_SIGNATURE"
    assert card["lifecycle_status"] == "DRAFT"
    assert client.get(inv, headers=owner).json()["locked_at"] is None

    returned = client.post(review + "/return-to-draft", headers=owner, json=body(reason="Проверка"))
    assert returned.status_code == 200, returned.text
    revision += 1
    assert returned.json()["round"]["state"] == "RETURNED"
    assert client.get(inv + "/reviews", headers=tenant).status_code == 403
    assert client.get(content_url, headers=tenant).status_code == 403
    assert upload_form(client, dispute_url, tenant, data).status_code == 403
    assert client.delete(f"{inv}/items/{item}", headers=owner,
                         params={"expected_revision": revision}).status_code == 200
    revision += 1
    history = client.get(inv + "/reviews", headers=owner).json()
    assert history["total"] == 1 and history["items"][0]["review_id"] == review_id
    response = client.get(f"{inv}/reviews/{review_id}", headers=owner)
    assert response.status_code == 200, response.text
    historic = response.json()
    assert len(historic["items"]) == 3
    assert client.get(content_url, headers=owner).content == jpeg()

    second = client.post(review + "/submit", headers=owner, json={"expected_revision": revision})
    assert second.status_code == 201, second.text
    revision += 1
    assert second.json()["round"]["round_number"] == 2
    new_review = client.get(review, headers=tenant).json()
    assert all(position["origin"] == "EXISTING_ITEM" for position in new_review["items"])
    assert new_review["progress"]["pending"] == 2
    old = client.post(f"{review}/items/{other}/confirm", headers=tenant, json=body())
    assert old.json()["error"]["code"] == "REVIEW_ROUND_CONFLICT"
    assert upload_form(client, dispute_url, tenant, data).json() == result
    assert db_session.scalar(select(ReviewEvidence.id).where(
        ReviewEvidence.id == UUID(photo["id"]),
    ))
    assert len(storage.put_keys) == 4


@pytest.mark.parametrize("mode", ["missing_photo", "gallery", "item_photo", "missing_condition"])
def test_submit_blockers(db_session, scenario, mode, media_client):
    client, headers_for = media_client
    inv, item, other, other_room, room = _ids(scenario)
    scenario.item.condition = "GOOD"
    scenario.other_item.condition = None if mode == "missing_condition" else "GOOD"
    db_session.commit()
    owner = headers_for(scenario.owner)
    revision = 1
    attachments = [(f"{inv}/rooms/{room}/photos", "CAMERA")]
    match mode:
        case "gallery":
            attachments.append((f"{inv}/rooms/{other_room}/photos", "GALLERY"))
        case "item_photo":
            attachments.append((f"{inv}/items/{other}/photos", "CAMERA"))
        case "missing_condition":
            attachments.append((f"{inv}/rooms/{other_room}/photos", "CAMERA"))
    for target, source in attachments:
        response = upload_form(client, target, owner, {
            "source": source, "expected_revision": str(revision), "client_upload_id": str(uuid4()),
        })
        assert response.status_code == 201, response.text
        revision += 1
    response = client.post(inv + "/review/submit", headers=owner, json={
        "expected_revision": revision,
    })
    assert response.status_code == 409, response.text
    assert response.json()["error"]["code"] == "INVENTORY_NOT_READY_FOR_REVIEW"
    blockers = response.json()["error"]["details"]["submission_blockers"]
    expected = (
        {"code": "ITEM_CONDITION_REQUIRED", "item_id": other} if mode == "missing_condition"
        else {"code": "ROOM_CAMERA_PHOTO_REQUIRED", "room_id": other_room}
    )
    assert expected in blockers
    assert client.get(inv + "/review", headers=owner).json()["inventory_revision"] == revision
    assert db_session.scalar(select(ItemReview.id).limit(1)) is None


def test_validation_lock_and_replay(db_session, ready, scenario, media_client, storage):
    client, headers_for = media_client
    inv, item, _, _, _ = _ids(scenario)
    owner, tenant = headers_for(scenario.owner), headers_for(scenario.tenant)
    response = client.post(inv + "/review/submit", headers=owner, json={"expected_revision": ready})
    review_id = response.json()["review_id"]
    endpoint = f"{inv}/review/items/{item}/dispute"
    data = form(review_id, ready + 1, comment="т" * 2000, proposed_changes=dumps({
        "description": None,
    }))
    assert upload_form(client, endpoint, tenant, data, mime="image/gif").status_code == 415
    assert upload_form(client, endpoint, tenant, {**data, "comment": " "}).status_code == 422
    forbidden_field = {**data, "owner_id": str(uuid4())}
    assert upload_form(client, endpoint, tenant, forbidden_field).status_code == 422
    assert upload_form(client, endpoint, tenant, {**data, "proposed_changes": '{"condition":null}'}
                       ).status_code == 422
    assert client.post(endpoint, headers=tenant, data=data).status_code == 415
    response = upload_form(client, endpoint, tenant, data)
    assert response.status_code == 201, response.text
    result = response.json()
    assert result["inventory_revision"] == ready + 2
    scenario.inventory.status = InventoryStatus.LOCKED
    scenario.inventory.locked_at = datetime.now(UTC)
    db_session.commit()
    assert upload_form(client, endpoint, tenant, data).json() == result
    assert client.get(inv + "/review", headers=tenant).json()["review_ready"] is False
    assert client.post(f"{inv}/review/items/{item}/resolve", headers=owner, json={
        "review_id": review_id, "expected_revision": ready + 2, "decision": "ACCEPT_CHANGE",
    }).status_code == 409
    assert db_session.scalar(select(MediaUpload.state).where(
        MediaUpload.media_id == UUID(result["evidence"]["id"]),
    )) == UploadState.READY
    assert len(storage.put_keys) == 3


def test_review_routes_are_documented(media_client):
    client, _ = media_client
    spec = client.get("/openapi.json").json()
    paths = {path: operations for path, operations in spec["paths"].items()
             if "/api/v1/" in path
             and ("/inventory/review" in path or "/review-evidence/" in path)}
    assert sum(len(operations) for operations in paths.values()) == 11
    for path, ops in paths.items():
        operation = next(iter(ops.values()))
        assert operation["security"]
        assert "401" in operation["responses"]
        if path.endswith(("/dispute", "/items")):
            form_schema = operation["requestBody"]["content"]["multipart/form-data"]["schema"]
            assert {"review_id", "expected_revision", "file"} <= set(form_schema["required"])
