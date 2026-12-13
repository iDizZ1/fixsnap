from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from io import BytesIO
from threading import Event

import pytest
from sqlalchemy import func, select
from sqlalchemy.orm import sessionmaker

from app.integrations.storage.exceptions import StorageUnavailableError
from app.modules.media import cleanup, service
from app.modules.media.cleanup import Result, candidates, run_batch
from app.modules.media.enums import TargetKind, UploadState, WriteOutcome
from app.modules.media.models import MediaUpload
from app.modules.media.repository import Target
from tests.inventory.helpers import make_scenario
from tests.media.helpers import add_attempt, journal, jpeg, make_upload_request


@pytest.fixture
def cleanup_factory(concurrent_auth_engine):
    return sessionmaker(concurrent_auth_engine, expire_on_commit=False)


def _attempt(
    factory, *, due_offset=timedelta(0), state=UploadState.PENDING,
    outcome=WriteOutcome.UNCONFIRMED,
):
    with factory.begin() as db:
        s = make_scenario(db)
        target = Target(s.contract.id, TargetKind.ROOM, s.room.id)
        request = make_upload_request(s.owner.id, target)
        due = db.scalar(select(func.clock_timestamp())) + due_offset
        entry = add_attempt(db, request, jpeg(), due=due, state=state, outcome=outcome)
        return entry.id, entry.storage_key


def _due_now(factory, attempt_id):
    with factory.begin() as db:
        db.get(MediaUpload, attempt_id).next_cleanup_at = (
            db.scalar(select(func.clock_timestamp())) - timedelta(seconds=1)
        )


def _save(storage, key, data):
    storage.put(key, BytesIO(data), content_type="image/jpeg", max_bytes=len(data))


def test_uncertain_put_rechecks_and_removes_late_verified_object(
    cleanup_factory, storage, media_settings,
):
    factory = cleanup_factory
    attempt, key = _attempt(
        factory, state=UploadState.CLEANUP_PENDING, outcome=WriteOutcome.UNKNOWN,
    )
    assert candidates(factory, 2) == [attempt]
    assert run_batch(factory, storage, media_settings, 1)[Result.RECHECK] == 1
    assert storage.delete_keys == []

    _save(storage, key, jpeg())
    _due_now(factory, attempt)
    assert run_batch(factory, storage, media_settings, 1)[Result.RECHECK] == 1
    assert storage.delete_keys == [key]
    assert not storage.exists(key)
    assert storage.opened_streams[-1].closed
    with factory() as db:
        entry = db.get(MediaUpload, attempt)
        assert entry.state == UploadState.CLEANUP_PENDING
        assert entry.next_cleanup_at > db.scalar(select(func.clock_timestamp()))
        assert entry.cleanup_attempts == 2


def test_expired_reservation_with_missing_outcome_leaves_late_object_for_review(
    cleanup_factory, storage, media_settings,
):
    factory = cleanup_factory
    attempt, key = _attempt(factory, due_offset=-timedelta(seconds=1))
    assert run_batch(factory, storage, media_settings, 1)[Result.RECHECK] == 1

    _save(storage, key, jpeg())
    _due_now(factory, attempt)
    assert run_batch(factory, storage, media_settings, 1)[Result.BLOCKED] == 1
    assert storage.exists(key)
    assert storage.delete_keys == []


def test_active_lease_is_untouched(cleanup_factory, storage, media_settings):
    factory = cleanup_factory
    attempt, key = _attempt(factory, due_offset=timedelta(minutes=5))
    _save(storage, key, jpeg())
    assert candidates(factory, 2) == []
    assert all(count == 0 for count in run_batch(factory, storage, media_settings, 1).values())
    with factory() as db:
        entry = db.get(MediaUpload, attempt)
        assert entry.state == UploadState.PENDING
        assert entry.cleanup_attempts == 0
    assert storage.exists(key)


def test_unknown_write_with_wrong_hash_requires_manual_review(
    cleanup_factory, storage, media_settings,
):
    factory = cleanup_factory
    attempt, key = _attempt(
        factory, state=UploadState.CLEANUP_PENDING, outcome=WriteOutcome.UNKNOWN,
    )
    data = jpeg()
    # Размер сохранён, но SHA-256 другой.
    _save(storage, key, bytes([data[0] ^ 1]) + data[1:])
    assert run_batch(factory, storage, media_settings, 1)[Result.BLOCKED] == 1
    assert storage.exists(key)
    assert storage.delete_keys == []
    with factory() as db:
        entry = db.get(MediaUpload, attempt)
        assert entry.cleanup_blocked
        assert entry.next_cleanup_at is None


def test_delete_error_is_retried_and_does_not_restore_photo(
    cleanup_factory, storage, storage_settings, media_settings, monkeypatch,
):
    factory = cleanup_factory
    with factory.begin() as db:
        s = make_scenario(db)
        request = make_upload_request(s.owner.id, Target(s.contract.id, TargetKind.ROOM, s.room.id))
    with factory() as db:
        result = service.upload(
            db, request, BytesIO(jpeg()), None, media_settings, storage_settings, lambda: storage,
        )
        service.delete_photo(db, request.actor_id, result.photo.id, 2)
        entry = journal(db, request.client_id)
        attempt, key = entry.id, entry.storage_key

    delete = storage.delete

    def unavailable(_key):
        raise StorageUnavailableError()

    monkeypatch.setattr(storage, "delete", unavailable)
    assert run_batch(factory, storage, media_settings, 1)[Result.RETRY] == 1
    assert storage.exists(key)
    monkeypatch.setattr(storage, "delete", delete)
    _due_now(factory, attempt)
    assert run_batch(factory, storage, media_settings, 1)[Result.DELETED] == 1
    assert not storage.exists(key)
    with factory() as db:
        assert db.get(MediaUpload, attempt).state == UploadState.DELETED
        assert db.get(MediaUpload, attempt).result_revision == 2


def test_cleanup_workers_do_not_share_a_live_claim(
    cleanup_factory, storage, media_settings, monkeypatch,
):
    factory = cleanup_factory
    _, key = _attempt(factory, state=UploadState.CLEANUP_PENDING, outcome=WriteOutcome.CONFIRMED)
    _save(storage, key, jpeg())
    started = Event()
    release = Event()
    delete = storage.delete

    def slow_delete(storage_key):
        started.set()
        assert release.wait(10)
        delete(storage_key)

    monkeypatch.setattr(storage, "delete", slow_delete)
    with ThreadPoolExecutor(max_workers=2) as pool:
        pending = pool.submit(run_batch, factory, storage, media_settings, 1)
        try:
            assert started.wait(10)
            other = pool.submit(run_batch, factory, storage, media_settings, 1)
            assert sum(other.result(timeout=10).values()) == 0
        finally:
            release.set()
        assert pending.result(timeout=10)[Result.DELETED] == 1
    assert storage.delete_keys == [key]


def test_stale_cleanup_claim_cannot_acknowledge_new_claim(cleanup_factory, media_settings):
    factory = cleanup_factory
    attempt, _ = _attempt(
        factory, state=UploadState.CLEANUP_PENDING, outcome=WriteOutcome.CONFIRMED,
    )
    first = cleanup._claim(factory, media_settings)
    with factory.begin() as db:
        db.get(MediaUpload, attempt).lease_until = (
            db.scalar(select(func.clock_timestamp())) - timedelta(seconds=1)
        )
    second = cleanup._claim(factory, media_settings)
    assert first.token != second.token
    assert not cleanup._finish(factory, first, Result.DELETED)
    with factory() as db:
        assert db.get(MediaUpload, attempt).cleanup_claim_id == second.token
    assert cleanup._finish(factory, second, Result.DELETED)


def test_cleanup_blocks_if_active_reference_exists(
    cleanup_factory, storage, storage_settings, media_settings,
):
    with cleanup_factory.begin() as db:
        s = make_scenario(db)
        request = make_upload_request(s.owner.id, Target(s.contract.id, TargetKind.ROOM, s.room.id))
    with cleanup_factory() as db:
        service.upload(
            db, request, BytesIO(jpeg()), None, media_settings, storage_settings, lambda: storage,
        )
        entry = journal(db, request.client_id)
        # Имитируем нарушение согласованности в журнале, сохраняя активную ссылку.
        due = db.scalar(select(func.clock_timestamp()))
        entry.state = UploadState.CLEANUP_PENDING
        entry.next_cleanup_at = due
        attempt, key = entry.id, entry.storage_key
        db.commit()
    assert run_batch(cleanup_factory, storage, media_settings, 1)[Result.BLOCKED] == 1
    assert storage.delete_keys == []
    assert storage.exists(key)
    with cleanup_factory() as db:
        assert db.get(MediaUpload, attempt).cleanup_blocked
