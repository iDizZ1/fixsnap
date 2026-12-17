from io import BytesIO

from sqlalchemy import func, select

from app.integrations.storage.exceptions import (
    StorageObjectAlreadyExistsError,
    StorageWriteOutcomeUnknownError,
)
from app.modules.documents.cleanup import cleanup
from app.modules.documents.config import DocumentSettings
from app.modules.documents.models import ActDocument, DocumentStorageAttempt
from app.modules.documents.worker import run_one


def test_late_write(signed, storage, monkeypatch):
    factory, uid = signed
    calls = []

    def delayed(key, file, **kwargs):
        calls.append((key, file.read(), kwargs))
        raise StorageWriteOutcomeUnknownError()

    put = storage.put
    monkeypatch.setattr(storage, "put", delayed)
    assert run_one(factory, storage) == "RETRY_WAIT"
    with factory.begin() as db:
        assert db.scalar(select(DocumentStorageAttempt.write_outcome)) == "UNKNOWN"
        db.get(ActDocument, uid).available_at = func.now()
    assert run_one(factory, storage) == "RETRY_WAIT"
    assert cleanup(factory, DocumentSettings(), 10, True) == 0
    with factory.begin() as db:
        db.get(ActDocument, uid).available_at = func.now()
    key, raw, kwargs = calls[0]
    put(key, BytesIO(raw), **kwargs)
    assert run_one(factory, storage) == "READY"
    assert len(calls) == 1
    with factory() as db:
        doc = db.get(ActDocument, uid)
        assert (doc.generation_attempts, doc.reconcile_attempts) == (1, 2)


def test_conflict(signed, storage, monkeypatch):
    factory, uid = signed

    def conflict(*args, **kwargs):
        raise StorageObjectAlreadyExistsError()

    monkeypatch.setattr(storage, "put", conflict)
    assert run_one(factory, storage) == "FAILED"
    with factory() as db:
        assert db.get(ActDocument, uid).last_error_code == "KEY_CONFLICT"
        assert db.scalar(select(DocumentStorageAttempt.state)) == "BLOCKED"
    assert cleanup(factory, DocumentSettings(), 100, True) == 0
