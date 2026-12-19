from datetime import timedelta
from uuid import UUID, uuid4

import pytest
from sqlalchemy import select

from app.modules.acts import service
from app.modules.acts.models import ActRevision, SignatureChallenge
from app.modules.acts.security import snapshot_digest
from app.modules.maintenance.models import ItemObservation
from tests.acts.helpers import sign
from tests.reviews.helpers import upload_form


@pytest.mark.parametrize("dispute", [False, True])
def test_checkout(active, db_session, media_client, auth_settings, dispute):
    db = db_session
    client, headers = media_client
    owner, tenant, outsider = map(headers, (active.owner, active.tenant, active.outsider))
    cid = active.contract.id
    root = f"/api/v1/contracts/{cid}"
    url = root + "/checkout"
    original = db.scalar(select(ActRevision))
    digest = original.sha256
    revision = active.inventory.revision
    assert client.get(url).status_code == 401
    assert client.get(url, headers=outsider).status_code == 404
    today = client.get(url, headers=owner).json()["local_today"]
    version = 0

    def post(path, actor=owner, status=200, **data):
        nonlocal version
        result = client.post(url + path, headers=actor, json=dict(expected_version=version, **data))
        assert result.status_code == status, result.text
        if status < 300:
            version += 1
            assert result.json()["checkout_version"] == version
        return result.json()

    def upload(path, actor, **fields):
        nonlocal version
        form = dict(client_upload_id=str(uuid4()), expected_version=str(version),
                    source="CAMERA", **fields)
        result = upload_form(client, url + path, actor, form)
        assert result.status_code == 201, result.text
        version += 1
        assert result.json()["checkout_version"] == version
        return form, result.json()["photo"]

    paths = client.get("/openapi.json").json()["paths"]
    routes = [v for k, v in paths.items() if "/checkout" in k or "/move-out/" in k]
    assert sum(len(methods) for methods in routes) == 21
    post("/start", status=409)
    post("/reschedule", planned_checkout_on=today, reason="По договорённости")
    post("/start", tenant)
    tasks = client.get(url + "/tasks", headers=tenant).json()["items"]
    assert len(tasks) == 4
    for task in tasks:
        path = "/tasks/" + task["id"] + "/photos"
        kind = "REPEAT" if task["reference_photo"] else "CONTEXT"
        form, photo = upload(path, tenant, capture_kind=kind, capture_note="Комната")
        assert client.get(photo["content_path"], headers=owner).status_code == 404
    post("/submit")
    assert client.get(photo["content_path"], headers=owner).status_code == 200
    first = "/tasks/" + tasks[0]["id"]
    assert client.get(url + "/comparison?limit=1", headers=owner).json()["total"] == 4
    assert client.get(url + first, headers=owner).json()["photo"]["sealed_at"]
    finding = post(first + "/findings", tenant, 201, description="Скол")["finding"]
    prefix = "/findings/" + finding["id"]
    proposal = post(prefix + "/proposal", classification="DAMAGE", deduction_minor=1500,
                    comment="Стоимость ремонта")["finding"]
    event = proposal["proposal_event_id"]
    if dispute:
        post(prefix + "/respond", tenant, decision="DISPUTE", classification="WEAR",
             proposed_minor=0, comment="Износ", proposal_event_id=event)
        post(prefix + "/record-disagreement", status=409, reason="Спор")
        for actor in (owner, tenant):
            upload(prefix + "/evidence", actor)
        post(prefix + "/record-disagreement", reason="Спор")
    else:
        post(prefix + "/respond", tenant, decision="AGREE", proposal_event_id=event)
    for index, task in enumerate(tasks):
        result = "CHANGES_REVIEWED" if not index else "NO_CHANGE"
        if not task["reference_photo"]:
            result = "CURRENT_ONLY"
        for actor in (owner, tenant):
            post("/tasks/" + task["id"] + "/reviewed", actor, result=result, comment="Осмотрено")
    events = client.get(url + "/events", headers=tenant).json()
    assert events["total"] == version
    amounts = client.get(url + "/deposit", headers=tenant).json()
    assert amounts["applied_deduction_minor"] == (0 if dispute else 1500)
    prepare = root + "/acts/move-out/prepare"
    response = client.post(prepare, headers=owner, json=dict(expected_version=version))
    assert response.status_code == 200, response.text
    act = service.get_act(db, active.owner.id, cid, UUID(response.json()["act"]["id"]))
    assert snapshot_digest(act.snapshot) == act.sha256
    assert act.has_disagreements == dispute
    # Между двумя актами в реальной аренде проходит период повторной выдачи кода.
    for row in db.scalars(select(SignatureChallenge)):
        row.created_at -= timedelta(seconds=auth_settings.otp_resend_seconds + 1)
    db.commit()
    sign(db, active.owner.id, cid, act, auth_settings)
    post(prefix + "/reopen", tenant, 409, reason="Повтор")
    signed = sign(db, active.tenant.id, cid, act, auth_settings)
    assert signed.lifecycle_status == "ARCHIVED"
    inbox = "/api/v1/notifications/"
    expected_path = root + "/acts/" + str(act.id)
    for headers, expected in (
        (owner, {"ACT_SIGNED"}), (tenant, {"ACT_READY_FOR_SIGNATURE", "ACT_SIGNED"}),
    ):
        notices = client.get(inbox, headers=headers).json()["items"]
        types = {n["event_type"] for n in notices if n["target"]["path"] == expected_path}
        assert types == expected
    assert signed.act.finalized_checkout_version == version + 1
    assert signed.inventory_revision == revision
    assert client.get(url + "/deposit", headers=tenant).json()["is_final"]
    assert upload_form(client, url + path, tenant, form).json()["photo"]["id"] == photo["id"]
    assert len(list(db.scalars(select(ItemObservation).where(
        ItemObservation.move_out_revision_id == act.id,
    )))) == 2
    assert original.sha256 == digest


def test_delete_and_retake(active, media_client):
    client, headers = media_client
    owner, tenant = headers(active.owner), headers(active.tenant)
    url = f"/api/v1/contracts/{active.contract.id}/checkout"
    version = 0

    def post(path, **fields):
        nonlocal version
        data = dict(expected_version=version, **fields)
        result = client.post(url + path, headers=owner, json=data)
        assert result.status_code in (200, 201), result.text
        version += 1
        return result.json()

    today = client.get(url, headers=owner).json()["local_today"]
    post("/reschedule", planned_checkout_on=today, reason="План")
    post("/start")
    tasks = client.get(url + "/tasks", headers=owner).json()["items"]
    first = "/tasks/" + tasks[0]["id"]
    data = dict(client_upload_id=str(uuid4()), expected_version="2",
                capture_kind="REPEAT", source="CAMERA")
    photo = upload_form(client, url + first + "/photos", owner, data).json()["photo"]
    path = url + first + "/photos/" + photo["id"] + "?expected_version=3"
    assert client.delete(path, headers=tenant).status_code == 404
    assert client.delete(path, headers=owner).json()["checkout_version"] == 4
    assert client.delete(path, headers=owner).status_code == 404
    version = 4
    for task in tasks:
        fields = dict(client_upload_id=str(uuid4()), expected_version=str(version), source="CAMERA",
                      capture_kind="CONTEXT", capture_note="Темно")
        response = upload_form(client, url + "/tasks/" + task["id"] + "/photos", owner, fields)
        assert response.status_code == 201
        version += 1
    post("/submit")
    finding = post(first + "/findings", description="Износ")["finding"]
    prefix = "/findings/" + finding["id"]
    proposal = post(prefix + "/proposal", classification="WEAR", deduction_minor=0,
                    comment="Потёртость")["finding"]
    result = client.post(url + prefix + "/respond", headers=tenant, json=dict(
        expected_version=version, proposal_event_id=proposal["proposal_event_id"], decision="AGREE",
    ))
    assert result.status_code == 200
    version += 1
    assert post(prefix + "/reopen", reason="Уточнить")["finding"]["state"] == "PENDING_OWNER"
    post("/retake", task_ids=[tasks[0]["id"]], reason="Добавить свет")
    pair = client.get(url + first, headers=tenant).json()
    assert pair["capture_generation"] == 2 and pair["photo"] is None
    assert pair["generations"][0]["findings"][0]["state"] == "SUPERSEDED"
    assert client.get(url, headers=owner).json()["progress"]["captured_tasks"] == 3
