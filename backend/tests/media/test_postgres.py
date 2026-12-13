"""Гонки Media с транзакциями описи на независимых соединениях."""

from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from io import BytesIO
from threading import Barrier, Event
from uuid import uuid4

import pytest
from sqlalchemy import event, func, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker

from app.core.exceptions import AppError
from app.modules.contracts.repository import lock_contract
from app.modules.inventory import repository as inventory_repository
from app.modules.inventory import service as inventory_service
from app.modules.inventory.enums import InventoryStatus
from app.modules.inventory.models import Inventory
from app.modules.media import repository, service
from app.modules.media.cleanup import Result, run_batch
from app.modules.media.enums import PhotoSource, TargetKind, UploadState
from app.modules.media.models import MediaFile, MediaUpload
from app.modules.media.repository import Target
from app.modules.users.models import User
from tests.inventory.helpers import make_contract, make_room, make_scenario
from tests.media.helpers import add_attempt, journal, jpeg, make_upload_request


@pytest.fixture
def two_targets(concurrent_auth_engine):
    with Session(concurrent_auth_engine) as db:
        s = make_scenario(db)
        contract = make_contract(db, s.property, s.owner)
        room = make_room(db, contract.inventory, s.owner)
        ids = (s.owner.id, s.inventory.id, s.room.id, s.item.id, s.contract.id)
        other = Target(contract.id, TargetKind.ROOM, room.id)
        db.commit()
    return ids, other


def _submit(engine, command, storage, storage_settings, settings):
    with Session(engine) as db:
        try:
            return service.upload(
                db, command, BytesIO(jpeg()), None, settings, storage_settings, lambda: storage,
            )
        except AppError as error:
            return error.code


@pytest.mark.parametrize("same_uuid", [False, True])
def test_concurrent_uploads_share_revision_and_idempotency(
    concurrent_auth_engine, two_targets, storage, storage_settings, media_settings,
    monkeypatch, same_uuid,
):
    (actor, inventory, room, _, contract), _ = two_targets
    engine = concurrent_auth_engine
    target = Target(contract, TargetKind.ROOM, room)
    first = make_upload_request(actor, target)
    second = first if same_uuid else make_upload_request(actor, target)
    writing = Event()
    release = Event()
    simultaneous_puts = Barrier(2, timeout=10)
    put = storage.put

    def gate(*args, **kwargs):
        writing.set()
        if same_uuid:
            assert release.wait(10)
        else:
            simultaneous_puts.wait()
        return put(*args, **kwargs)

    monkeypatch.setattr(storage, "put", gate)
    with ThreadPoolExecutor(max_workers=2) as pool:
        args = storage, storage_settings, media_settings
        left = pool.submit(_submit, engine, first, *args)
        try:
            assert writing.wait(10)
            right = pool.submit(_submit, engine, second, *args)
            if same_uuid:
                assert right.result(timeout=10) == "MEDIA_UPLOAD_IN_PROGRESS"
        finally:
            release.set()
        results = [left.result(timeout=10), right.result(timeout=10)]
    errors = [result for result in results if isinstance(result, str)]
    assert errors == ["MEDIA_UPLOAD_IN_PROGRESS" if same_uuid else "INVENTORY_REVISION_CONFLICT"]
    with Session(engine) as db:
        assert db.get(Inventory, inventory).revision == 2
        assert db.scalar(select(func.count()).select_from(MediaFile)) == 1
        assert db.scalar(select(func.count()).select_from(MediaUpload)) == (1 if same_uuid else 2)
        codes = db.scalars(select(MediaUpload.state)).all()
        assert codes.count(UploadState.READY) == 1
        assert codes.count(UploadState.CLEANUP_PENDING) == int(not same_uuid)
    assert len(storage.put_keys) == (1 if same_uuid else 2)


def test_pending_quota_is_per_user_across_contracts(
    concurrent_auth_engine, two_targets, storage, storage_settings, media_settings, monkeypatch,
):
    (actor, _, room, _, contract), other = two_targets
    engine = concurrent_auth_engine
    first = make_upload_request(actor, Target(contract, TargetKind.ROOM, room))
    second = make_upload_request(actor, other)
    settings = media_settings.model_copy(update={"user_max_pending": 1})
    writing = Event()
    release = Event()
    put = storage.put

    def gate(*args, **kwargs):
        writing.set()
        assert release.wait(10)
        return put(*args, **kwargs)

    monkeypatch.setattr(storage, "put", gate)
    args = storage, storage_settings, settings
    with ThreadPoolExecutor(max_workers=2) as pool:
        left = pool.submit(_submit, engine, first, *args)
        try:
            assert writing.wait(10)
            right = pool.submit(_submit, engine, second, *args)
            assert right.result(timeout=10) == "MEDIA_QUOTA_EXCEEDED"
        finally:
            release.set()
        assert left.result(timeout=10).inventory_revision == 2
    assert len(storage.put_keys) == 1


@pytest.mark.parametrize("mutation", [
    "delete_room", "delete_item", "delete_photo", "lock", "expire",
])
def test_finalization_rechecks_after_storage_io(
    concurrent_auth_engine, two_targets, storage, storage_settings, media_settings,
    monkeypatch, mutation,
):
    (actor, inventory_id, room, item, contract), _ = two_targets
    engine = concurrent_auth_engine
    args = storage, storage_settings, media_settings
    revision = 1
    if mutation == "delete_photo":
        original = _submit(
            engine, make_upload_request(actor, Target(contract, TargetKind.ROOM, room)), *args,
        )
        revision = 2
    request = make_upload_request(actor, Target(contract, TargetKind.ITEM, item), revision=revision)
    writing = Event()
    release = Event()
    put = storage.put

    def gate(*args, **kwargs):
        writing.set()
        assert release.wait(10)
        return put(*args, **kwargs)

    monkeypatch.setattr(storage, "put", gate)
    with ThreadPoolExecutor(max_workers=1) as pool:
        pending = pool.submit(_submit, engine, request, *args)
        try:
            assert writing.wait(10)
            with Session(engine) as db:
                if mutation == "lock":
                    # Имитация перехода этапа 5 под общим порядком блокировок.
                    lock_contract(db, contract)
                    inv = inventory_repository.get_inventory_for_contract(db, contract, lock=True)
                    inv.status = InventoryStatus.LOCKED
                    inv.locked_at = datetime.now(UTC)
                    db.commit()
                elif mutation == "expire":
                    entry = journal(db, request.client_id)
                    entry.lease_until = (
                        db.scalar(select(func.clock_timestamp())) - timedelta(seconds=1)
                    )
                    db.commit()
                    assert run_batch(sessionmaker(engine), storage, media_settings, 1)[
                        Result.RECHECK
                    ] == 1
                elif mutation == "delete_photo":
                    service.delete_photo(db, actor, original.photo.id, revision)
                elif mutation == "delete_room":
                    inventory_service.delete_draft_room(db, db.get(User, actor), contract, room, 1)
                else:
                    inventory_service.delete_draft_item(db, db.get(User, actor), contract, item, 1)
        finally:
            release.set()
        assert pending.result(timeout=10) == {
            "delete_photo": "INVENTORY_REVISION_CONFLICT",
            "lock": "INVALID_STATE", "expire": "MEDIA_UPLOAD_CONFLICT",
            "delete_room": "INVENTORY_REVISION_CONFLICT",
            "delete_item": "INVENTORY_REVISION_CONFLICT",
        }[mutation]
    with Session(engine) as db:
        assert db.scalar(select(func.count()).select_from(MediaFile)) == 0
        assert journal(db, request.client_id).state == UploadState.CLEANUP_PENDING
        assert db.get(Inventory, inventory_id).revision == (
            revision if mutation in {"lock", "expire"} else revision + 1
        )
    completed = run_batch(sessionmaker(engine), storage, media_settings, 3)
    assert completed[Result.DELETED] == (2 if mutation == "delete_photo" else 1)


def test_list_revision_and_total_share_snapshot(
    concurrent_auth_engine, two_targets, storage, storage_settings, media_settings,
):
    (actor, _, room, _, contract), _ = two_targets
    engine = concurrent_auth_engine
    target = Target(contract, TargetKind.ROOM, room)
    snapshot_taken = Event()
    write_complete = Event()

    def read():
        with Session(engine) as db:
            connection = db.connection()

            def after_select(_conn, _cursor, statement, _params, _context, _many):
                if statement.lstrip().upper().startswith("SELECT"):
                    snapshot_taken.set()
                    assert write_complete.wait(10)

            event.listen(connection, "after_cursor_execute", after_select)
            try:
                return repository.list_photos(db, actor, target, 20, 0)
            finally:
                event.remove(connection, "after_cursor_execute", after_select)

    with ThreadPoolExecutor(max_workers=1) as pool:
        pending = pool.submit(read)
        try:
            assert snapshot_taken.wait(10)
            command = make_upload_request(actor, target)
            with Session(engine) as db:
                db.execute(text("SET LOCAL statement_timeout = '5s'"))
                assert service.upload(
                    db, command, BytesIO(jpeg()), None, media_settings, storage_settings,
                    lambda: storage,
                ).inventory_revision == 2
        finally:
            write_complete.set()
        old = pending.result(timeout=10)
    assert (old.items, old.total, old.inventory_revision) == ([], 0, 1)
    with Session(engine) as db:
        new = repository.list_photos(db, actor, target, 20, 0)
    assert (len(new.items), new.total, new.inventory_revision) == (1, 1, 2)


@pytest.mark.parametrize(("changes", "constraint"), [
    ({"inventory_room_id": None}, "ck_media_files_one_target"),
    ({"size_bytes": 0}, "ck_media_files_positive_size"),
    ({"width": 0}, "ck_media_files_positive_dimensions"),
    ({"sha256": "A" * 64}, "ck_media_files_sha256_format"),
    ({"content_type": "image/gif"}, "ck_media_files_content_type"),
    ({"latitude": 10}, "ck_media_files_coordinate_pair"),
    ({"latitude": 100, "longitude": 2}, "ck_media_files_coordinate_pair"),
    ({"angle_key": "x" * 65}, "ck_media_files_angle_length"),
    ({"storage_key": "images/foreign.jpg"}, "fk_media_files_id_storage_key_media_uploads"),
])
def test_media_file_constraints(db_session, scenario, photo_targets, changes, constraint):
    command = make_upload_request(scenario.owner.id, photo_targets[TargetKind.ROOM])
    entry = add_attempt(db_session, command, jpeg())
    values = {
        "id": entry.media_id, "inventory_room_id": scenario.room.id,
        "uploaded_by_user_id": scenario.owner.id, "storage_key": entry.storage_key,
        "content_type": "image/jpeg", "size_bytes": entry.reserved_size_bytes,
        "sha256": entry.expected_sha256, "width": 20, "height": 10,
        "source": PhotoSource.GALLERY, "received_at": datetime.now(UTC),
    }
    with pytest.raises(IntegrityError) as error, db_session.begin_nested():
        db_session.add(MediaFile(**(values | changes)))
        db_session.flush()
    assert error.value.orig.diag.constraint_name == constraint


def test_unique_upload_client_and_storage_key(db_session, scenario, photo_targets):
    command = make_upload_request(scenario.owner.id, photo_targets[TargetKind.ITEM])
    entry = add_attempt(db_session, command, jpeg())
    with pytest.raises(IntegrityError) as duplicate_id, db_session.begin_nested():
        add_attempt(db_session, command, jpeg())
    assert duplicate_id.value.orig.diag.constraint_name == (
        "uq_media_uploads_actor_id_client_upload_id"
    )
    with pytest.raises(IntegrityError) as duplicate_key, db_session.begin_nested():
        another = make_upload_request(scenario.owner.id, command.target, client_id=uuid4())
        second = add_attempt(db_session, another, jpeg())
        second.storage_key = entry.storage_key
        db_session.flush()
    assert duplicate_key.value.orig.diag.constraint_name == "uq_media_uploads_storage_key"
