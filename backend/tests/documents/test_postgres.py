import pytest
from sqlalchemy import func, select, update
from sqlalchemy.exc import DBAPIError

from app.modules.documents import repository, worker
from app.modules.documents.config import DocumentSettings
from app.modules.documents.models import ActDocument, DocumentStorageAttempt
from app.modules.notifications.models import NotificationEvent


def test_publish(signed, storage):
    factory, uid = signed
    assert worker.run_one(factory, storage) == "READY"
    with factory() as db:
        notifications = db.scalars(select(NotificationEvent).where(
            NotificationEvent.event_type == "PDF_READY",
        )).all()
        assert len(notifications) == 2
        assert {event.aggregate_id for event in notifications} == {uid}
        assert len({event.recipient_user_id for event in notifications}) == 2
    with factory() as db:
        doc = db.get(ActDocument, uid)
        attempt = db.get(DocumentStorageAttempt, doc.final_attempt_id)
        assert attempt.state == "REFERENCED"
        assert attempt.page_count > 1
        with storage.open(attempt.storage_key) as file:
            assert file.read(5) == b"%PDF-"
    for model in (ActDocument, DocumentStorageAttempt):
        with pytest.raises(DBAPIError), factory.begin() as db:
            db.execute(update(model).values(last_error_code="BAD"))
    assert worker.run_one(factory, storage) is None


def test_stale_worker(signed):
    factory, uid = signed
    cfg = DocumentSettings()
    first = repository.claim_next(factory, cfg)
    assert repository.claim_next(factory, cfg) is None
    with factory.begin() as db:
        db.get(ActDocument, uid).lease_until = func.now()
    second = repository.claim_next(factory, cfg)
    assert first.token != second.token
    with pytest.raises(repository.LostClaim):
        repository.renew(factory, first, cfg)
    with factory() as db:
        assert db.scalar(select(ActDocument.generation_attempts)) == 2
