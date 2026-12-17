from io import BytesIO

from sqlalchemy import func, select

from app.integrations.storage.exceptions import (
    StorageAccessError,
    StorageObjectAlreadyExistsError,
    StorageWriteOutcomeUnknownError,
)
from app.modules.documents.cleanup import cleanup
from app.modules.documents.config import DocumentSettings
from app.modules.documents.models import ActDocument, DocumentStorageAttempt
from app.modules.documents.worker import run_one
from app.scripts.documents import retry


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


def test_rejected_attempt_cleanup(signed, storage, monkeypatch):
    factory, uid = signed
    cfg = DocumentSettings()

    def rejected(*args, **kwargs):
        raise StorageAccessError()

    with monkeypatch.context() as patch:
        patch.setattr(storage, "put", rejected)
        assert run_one(factory, storage) == "RETRY_WAIT"
    assert cleanup(factory, cfg, 10) == 1
    with factory.begin() as db:
        assert db.scalar(select(DocumentStorageAttempt.state)) == "ABANDONED"
        db.get(ActDocument, uid).available_at = func.now()
    assert run_one(factory, storage) == "READY"
    assert cleanup(factory, cfg, 10, True) == 1
    assert cleanup(factory, cfg, 10, True) == 0
    with factory() as db:
        assert set(db.scalars(select(DocumentStorageAttempt.state))) == {"REFERENCED", "DELETED"}
    assert not any(k.startswith("documents/") for k in storage.delete_keys)


def test_retry_unknown_uses_same_key(signed, storage, monkeypatch):
    factory, uid = signed
    cfg = DocumentSettings(max_reconcile_attempts=1, max_manual_retry_cycles=1)
    calls = []

    def unknown(key, *args, **kwargs):
        calls.append(key)
        raise StorageWriteOutcomeUnknownError()

    monkeypatch.setattr(storage, "put", unknown)
    assert run_one(factory, storage, cfg) == "RETRY_WAIT"
    with factory.begin() as db:
        db.get(ActDocument, uid).available_at = func.now()
    assert run_one(factory, storage, cfg) == "FAILED"
    assert retry(factory, uid, cfg)
    assert run_one(factory, storage, cfg) == "FAILED"
    assert not retry(factory, uid, cfg)
    with factory() as db:
        assert calls == [db.scalar(select(DocumentStorageAttempt.storage_key))]
        assert db.get(ActDocument, uid).reconcile_attempts == 2
