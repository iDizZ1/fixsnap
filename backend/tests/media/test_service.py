from dataclasses import replace
from datetime import timedelta
from io import BytesIO

import pytest
from sqlalchemy import func, select
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session, sessionmaker

from app.core.exceptions import ServiceUnavailableError
from app.integrations.storage.exceptions import (
    StorageAccessError,
    StorageObjectAlreadyExistsError,
    StorageWriteOutcomeUnknownError,
)
from app.modules.inventory.models import Inventory
from app.modules.media import service
from app.modules.media.cleanup import Result, run_batch
from app.modules.media.enums import TargetKind, UploadState, WriteOutcome
from app.modules.media.exceptions import MediaQuotaError, UploadConflictError
from app.modules.media.models import MediaFile, MediaUpload
from app.modules.media.repository import Target
from tests.inventory.helpers import make_scenario
from tests.media.helpers import journal, jpeg, make_upload_request


@pytest.fixture
def committed_target(concurrent_auth_engine):
    with Session(concurrent_auth_engine) as db:
        scenario = make_scenario(db)
        target = Target(scenario.contract.id, TargetKind.ITEM, scenario.item.id)
        result = scenario.owner.id, target, scenario.inventory.id
        db.commit()
    return result


def _failing_session(engine, *, commit_number, persist):
    class FaultySession(Session):
        commits = 0

        def commit(self):
            self.commits += 1
            if self.commits != commit_number:
                return super().commit()
            if persist:
                super().commit()
            raise OperationalError(None, None, RuntimeError("Утерян ответ COMMIT"))

    return FaultySession(engine)


@pytest.mark.parametrize(("stage", "persist"), [(1, False), (1, True), (2, False), (2, True)])
def test_uncertain_commit(
    concurrent_auth_engine, committed_target, storage, storage_settings, media_settings,
    stage, persist,
):
    actor_id, target, inventory_id = committed_target
    request = make_upload_request(actor_id, target)
    engine = concurrent_auth_engine
    with _failing_session(engine, commit_number=stage, persist=persist) as db:
        if persist:
            result = service.upload(
                db, request, BytesIO(jpeg()), None, media_settings, storage_settings,
                lambda: storage,
            )
            assert result.inventory_revision == 2
        else:
            with pytest.raises(ServiceUnavailableError):
                service.upload(
                    db, request, BytesIO(jpeg()), None, media_settings, storage_settings,
                    lambda: storage,
                )

    with Session(engine) as db:
        assert db.get(Inventory, inventory_id).revision == (2 if persist else 1)
        assert db.scalar(select(func.count()).select_from(MediaFile)) == int(persist)
        if not persist and stage == 1:
            assert db.scalar(select(func.count()).select_from(MediaUpload)) == 0
            assert storage.put_keys == []
            return
        entry = journal(db, request.client_id)
        assert entry.state == (UploadState.READY if persist else UploadState.CLEANUP_PENDING)
        assert storage.put_keys == [entry.storage_key]
        assert storage.exists(entry.storage_key)
    assert storage.delete_keys == []


@pytest.mark.parametrize(("fault", "outcome", "blocked"), [
    ("409", WriteOutcome.UNKNOWN, False),
    ("412", WriteOutcome.KEY_CONFLICT, True),
    ("mismatch", WriteOutcome.UNKNOWN, True),
    ("denied", WriteOutcome.REJECTED, False),
])
def test_unconfirmed_put_outcomes(
    concurrent_auth_engine, committed_target, storage, storage_settings, media_settings,
    monkeypatch, fault, outcome, blocked,
):
    actor_id, target, inventory_id = committed_target
    request = make_upload_request(actor_id, target)
    engine = concurrent_auth_engine
    put = storage.put

    def failing_put(*args, **kwargs):
        if fault == "denied":
            raise StorageAccessError()
        stored = put(*args, **kwargs)
        if fault == "409":
            raise StorageWriteOutcomeUnknownError()
        if fault == "412":
            raise StorageObjectAlreadyExistsError()
        return replace(stored, key="images/another.jpg")

    monkeypatch.setattr(storage, "put", failing_put)
    with Session(engine) as db:
        with pytest.raises(ServiceUnavailableError):
            service.upload(
                db, request, BytesIO(jpeg()), None, media_settings, storage_settings,
                lambda: storage,
            )
        with pytest.raises(UploadConflictError):
            service.upload(
                db, request, BytesIO(jpeg()), None, media_settings, storage_settings,
                lambda: storage,
            )
        entry = journal(db, request.client_id)
        key = entry.storage_key
        assert (entry.state, entry.write_outcome, entry.cleanup_blocked) == (
            UploadState.CLEANUP_PENDING, outcome, blocked,
        )
        assert db.get(Inventory, inventory_id).revision == 1
    results = run_batch(sessionmaker(engine), storage, media_settings, 1)
    assert len(storage.put_keys) == int(fault != "denied")
    assert results[Result.RECHECK] == int(fault == "409")
    assert storage.exists(key) is blocked
    assert storage.delete_keys == ([key] if fault == "409" else [])


@pytest.mark.parametrize("operation", ["delete", "unknown_write"])
def test_cleanup_schedule_uses_database_clock(
    concurrent_auth_engine, committed_target, storage, storage_settings, media_settings,
    monkeypatch, operation,
):
    actor_id, target, _ = committed_target
    engine = concurrent_auth_engine
    request = make_upload_request(actor_id, target)
    with Session(engine) as db:
        before = db.scalar(select(func.clock_timestamp()))
        ahead = before + timedelta(days=1)

    class AheadClock:
        @staticmethod
        def now(tz):
            return ahead.astimezone(tz)

    # Имитируем часы приложения, опережающие сервер БД на сутки.
    monkeypatch.setattr(service, "datetime", AheadClock, raising=False)
    with Session(engine) as db:
        if operation == "delete":
            result = service.upload(
                db, request, BytesIO(jpeg()), None, media_settings, storage_settings,
                lambda: storage,
            )
            service.delete_photo(db, actor_id, result.photo.id, result.inventory_revision)
        else:
            put = storage.put

            def uncertain_put(*args, **kwargs):
                put(*args, **kwargs)
                raise StorageWriteOutcomeUnknownError()

            monkeypatch.setattr(storage, "put", uncertain_put)
            with pytest.raises(ServiceUnavailableError):
                service.upload(
                    db, request, BytesIO(jpeg()), None, media_settings, storage_settings,
                    lambda: storage,
                )
        entry = journal(db, request.client_id)
        now = db.scalar(select(func.clock_timestamp()))
        assert entry.state == UploadState.CLEANUP_PENDING
        assert before <= entry.next_cleanup_at <= now
        key = entry.storage_key
    result = run_batch(sessionmaker(engine), storage, media_settings, 1)
    expected = Result.DELETED if operation == "delete" else Result.RECHECK
    assert result[expected] == 1
    assert storage.delete_keys == [key]
    assert not storage.exists(key)


def test_rollback_delete_preserves_active_bytes(
    concurrent_auth_engine, committed_target, storage, storage_settings, media_settings,
):
    actor_id, target, inventory_id = committed_target
    request = make_upload_request(actor_id, target)
    engine = concurrent_auth_engine
    with Session(engine) as db:
        result = service.upload(
            db, request, BytesIO(jpeg()), None, media_settings, storage_settings,
            lambda: storage,
        )
    with _failing_session(engine, commit_number=1, persist=False) as db:
        with pytest.raises(OperationalError):
            service.delete_photo(db, actor_id, result.photo.id, 2)
    with Session(engine) as db:
        assert db.get(Inventory, inventory_id).revision == 2
        assert db.get(MediaFile, result.photo.id) is not None
        entry = journal(db, request.client_id)
        assert entry.state == UploadState.READY
        assert storage.exists(entry.storage_key)
    assert run_batch(sessionmaker(engine), storage, media_settings, 1)[Result.DELETED] == 0
    assert storage.delete_keys == []


@pytest.mark.parametrize("limit", ["count", "active_bytes", "unsettled"])
def test_quota_blocks_before_second_write(
    concurrent_auth_engine, committed_target, storage, storage_settings, media_settings, limit,
):
    actor_id, target, inventory_id = committed_target
    data = jpeg()
    first = make_upload_request(actor_id, target)
    engine = concurrent_auth_engine
    with Session(engine) as db:
        result = service.upload(
            db, first, BytesIO(data), None, media_settings, storage_settings, lambda: storage,
        )
        revision = 2
        if limit == "unsettled":
            service.delete_photo(db, actor_id, result.photo.id, revision)
            revision = 3
        settings = media_settings.model_copy(update={
            {"count": "item_max_photos", "active_bytes": "contract_max_bytes",
             "unsettled": "contract_max_unsettled_bytes"}[limit]: (
                1 if limit == "count" else len(data)
            ),
        })
        second = make_upload_request(actor_id, target, revision=revision)
        with pytest.raises(MediaQuotaError):
            service.upload(
                db, second, BytesIO(data), None, settings, storage_settings, lambda: storage,
            )
        assert db.get(Inventory, inventory_id).revision == revision
        assert len(storage.put_keys) == 1
