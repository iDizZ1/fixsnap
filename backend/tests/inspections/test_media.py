import pytest

from app.core.exceptions import InvalidStateError
from app.modules.inspections import repository as repo
from app.modules.inspections import schemas, service
from app.modules.media.exceptions import UploadConflictError
from tests.inspections.helpers import attach, command


def test_retake_and_replay(db_session, active, assets):
    db = db_session
    owner, tenant, cid = active.owner.id, active.tenant.id, active.contract.id
    card = service.create(db, owner, cid, schemas.Create(room_ids=[active.room.id]))
    start = schemas.Command(expected_version=1)
    card = service.mutate(db, tenant, cid, card.id, "START", start)
    tasks = list(repo.View(db, repo.get(db, tenant, cid, card.id), tenant).tasks)
    cmd = command(db, card, tasks[0])
    photo = attach(db, cmd, assets)
    assert attach(db, cmd, assets) == photo
    with pytest.raises(UploadConflictError):
        attach(db, cmd, assets, "red")
    card.version = 3
    attach(db, command(db, card, tasks[1]), assets)
    service.mutate(db, tenant, cid, card.id, "SUBMIT", schemas.Command(expected_version=4))
    service.mutate(db, owner, cid, card.id, "ASSESS", schemas.Assessment(
        expected_version=5, photo_id=photo.photo.id, comparison_status="CHANGES_FOUND",
        findings=[dict(kind="DAMAGE", description="Царапина")],
    ), tasks[0])
    card = service.mutate(db, owner, cid, card.id, "RETAKE", schemas.Retake(
        expected_version=6, task_ids=[tasks[0]], reason="Ближе",
    ))
    assert card.progress["remaining_tasks"] == 1
    attach(db, command(db, card, tasks[0]), assets)
    service.mutate(db, tenant, cid, card.id, "SUBMIT", schemas.Command(expected_version=8))
    assert attach(db, cmd, assets) == photo
    with pytest.raises(InvalidStateError):
        service.mutate(db, owner, cid, card.id, "ASSESS", schemas.Assessment(
            expected_version=9, photo_id=photo.photo.id, comparison_status="NO_CHANGE", findings=[],
        ), tasks[0])
    view = repo.View(db, repo.get(db, owner, cid, card.id), owner)
    pair = view.pair(view.task(tasks[0]), history=True)
    assert pair["comparison_status"] == "PENDING"
    assert pair["history"][0]["findings"][0]["description"] == "Царапина"
