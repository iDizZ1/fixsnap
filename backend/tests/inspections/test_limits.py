from uuid import uuid4

import pytest
from sqlalchemy import select

from app.core.exceptions import InvalidStateError, NotFoundError, ServiceUnavailableError
from app.modules.acts.models import ActRevision
from app.modules.inspections import repository as repo
from app.modules.inspections import schemas, service
from app.modules.inspections.config import settings
from app.modules.inspections.exceptions import Quota
from app.modules.inspections.models import Inspection, InspectionPhoto
from app.modules.media.exceptions import UploadConflictError
from tests.inspections.helpers import attach, command
from tests.media.helpers import journal


def test_invalid_signed_digest(db_session, active):
    db = db_session
    owner, cid, room = active.owner.id, active.contract.id, active.room.id
    revision = db.scalar(select(ActRevision).where(ActRevision.state == "SIGNED"))
    revision.snapshot = dict(revision.snapshot, schema_version=2)
    db.flush()
    with pytest.raises(ServiceUnavailableError):
        service.create(db, owner, cid, schemas.Create(room_ids=[room]))
    assert db.scalar(select(Inspection.id)) is None


@pytest.fixture
def submitted(db_session, active, assets):
    db = db_session
    owner, tenant, cid = active.owner.id, active.tenant.id, active.contract.id
    card = service.create(db, owner, cid, schemas.Create(room_ids=[active.room.id]))
    card = service.mutate(db, tenant, cid, card.id, "START", schemas.Command(expected_version=1))
    room, item = repo.View(db, repo.get(db, tenant, cid, card.id), tenant).tasks
    cmd = command(db, card, room)
    first = attach(db, cmd, assets)
    card.version = first.inspection_version
    second = attach(db, command(db, card, item), assets)
    card = service.mutate(db, tenant, cid, card.id, "SUBMIT",
                          schemas.Command(expected_version=second.inspection_version))
    return card, cmd, first, second


def test_cancel_during_retake(submitted, assets, db_session):
    card, cmd, first, second = submitted
    db = db_session
    owner, cid = card.requested_by_user_id, card.contract_id
    card = service.mutate(db, owner, cid, card.id, "RETAKE", schemas.Retake(
        expected_version=5, task_ids=[first.task_id], reason="Свет",
    ))
    draft = command(db, card, first.task_id)
    replacement = attach(db, draft, assets)
    cancelled = service.mutate(db, owner, cid, card.id, "CANCEL",
                               schemas.Cancel(expected_version=7, reason="Отмена"))
    assert cancelled.version == 8
    assert db.get(InspectionPhoto, replacement.photo.id) is None
    assert journal(db, draft.client_id).state == "CLEANUP_PENDING"
    assert db.get(InspectionPhoto, second.photo.id).sealed_at
    assert db.get(InspectionPhoto, first.photo.id).superseded_at
    assert attach(db, cmd, assets) == first
    with pytest.raises(UploadConflictError):
        attach(db, draft, assets)
    assert db.get(Inspection, card.id).version == 8


def test_checkout_replay(submitted, active, assets, db_session):
    card, cmd, first, _ = submitted
    db = db_session
    # До этапа 7.3 переход моделируется после окончания всех операций записи.
    active.contract.lifecycle_status = "CHECKOUT"
    db.commit()
    assert attach(db, cmd, assets) == first
    with pytest.raises(InvalidStateError):
        service.mutate(db, card.requested_by_user_id, card.contract_id, card.id, "CANCEL",
                       schemas.Cancel(expected_version=5, reason="Отмена"))
    assert db.get(Inspection, card.id).version == 5


def test_assessment_rollback_and_limit(submitted, db_session, monkeypatch):
    card, _, first, _ = submitted
    db = db_session
    owner, cid = card.requested_by_user_id, card.contract_id
    body = dict(photo_id=first.photo.id, comparison_status="CHANGES_FOUND")
    findings = [dict(kind="WEAR", description="Износ"), dict(kind="DAMAGE", description="Скол")]
    service.mutate(db, owner, cid, card.id, "ASSESS", schemas.Assessment(
        expected_version=5, findings=findings, **body,
    ), first.task_id)
    findings[1] = dict(kind="PREVIOUSLY_RESOLVED", description="Ремонт",
                       maintenance_observation_id=uuid4())
    with pytest.raises(NotFoundError):
        service.mutate(db, owner, cid, card.id, "ASSESS", schemas.Assessment(
            expected_version=6, findings=findings, **body,
        ), first.task_id)
    monkeypatch.setattr(settings(), "max_sealed_photos_per_task", 1)
    with pytest.raises(Quota):
        service.mutate(db, owner, cid, card.id, "RETAKE", schemas.Retake(
            expected_version=6, task_ids=[first.task_id], reason="Повторить",
        ))
    view = repo.View(db, repo.get(db, owner, cid, card.id), owner)
    assert view.obj.version == 6
    assert [f.kind for f in view.findings[first.photo.id]] == ["WEAR", "DAMAGE"]
