from concurrent.futures import ThreadPoolExecutor
from threading import Barrier, Event

import pytest
from sqlalchemy import event, func, select
from sqlalchemy.exc import SQLAlchemyError

from app.modules.documents.config import DocumentSettings
from app.modules.documents.models import ActDocument, DocumentStorageAttempt
from app.modules.documents.repository import claim_next
from app.modules.documents.worker import run_one


def test_claim_once(signed):
    factory, _ = signed
    gate = Barrier(2, timeout=15)

    def grab(_):
        gate.wait()
        return claim_next(factory, DocumentSettings())

    with ThreadPoolExecutor(2) as pool:
        assert sum(bool(result) for result in pool.map(grab, range(2))) == 1


def test_expired_after_put(signed, storage, monkeypatch):
    factory, uid = signed
    written, resume = Event(), Event()
    put = storage.put

    def delayed(*args, **kwargs):
        stored = put(*args, **kwargs)
        written.set()
        assert resume.wait(30)
        return stored

    monkeypatch.setattr(storage, "put", delayed)
    with ThreadPoolExecutor(1) as pool:
        task = pool.submit(run_one, factory, storage)
        try:
            assert written.wait(30)
            with factory.begin() as db:
                db.get(ActDocument, uid).lease_until = func.now()
            assert run_one(factory, storage) == "READY"
        finally:
            resume.set()
        assert task.result(10) == "LOST"
    with factory() as db:
        assert db.scalar(select(DocumentStorageAttempt.state)) == "REFERENCED"
    assert len([k for k in storage.put_keys if k.startswith("documents/")]) == 1
    assert not any(k.startswith("documents/") for k in storage.delete_keys)


@pytest.mark.parametrize("stage", ["CANDIDATE", "REFERENCED"])
def test_commit_response_lost(signed, storage, stage):
    factory, uid = signed
    simulated = []

    @event.listens_for(factory, "before_flush")
    def detect(db, *_):
        if any(isinstance(row, DocumentStorageAttempt) and row.state == stage
               for row in db.new | db.dirty):
            db.info["lose_response"] = True

    @event.listens_for(factory, "after_commit")
    def lost(db):
        if db.info.get("lose_response"):
            simulated.append(stage)
            raise SQLAlchemyError("Потерян ответ после фиксации")

    assert run_one(factory, storage) == "READY"
    assert simulated == [stage]
    with factory() as db:
        assert db.get(ActDocument, uid).state == "READY"
    assert len([k for k in storage.put_keys if k.startswith("documents/")]) == 1


def test_no_put_if_reservation_did_not_commit(signed, storage):
    factory, uid = signed

    @event.listens_for(factory, "before_flush")
    def fail(db, *_):
        if any(isinstance(row, DocumentStorageAttempt) for row in db.new):
            raise SQLAlchemyError("Не удалось зафиксировать резервирование")

    assert run_one(factory, storage) == "RETRY_WAIT"
    with factory() as db:
        assert db.scalar(select(DocumentStorageAttempt)) is None
        assert db.get(ActDocument, uid).generation_attempts == 1
    assert not any(k.startswith("documents/") for k in storage.put_keys)
