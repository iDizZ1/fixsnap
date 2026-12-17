"""Независимые соединения и управляемые окна между резервом и финализацией."""

from concurrent.futures import ThreadPoolExecutor
from threading import Barrier, Event

import pytest
from sqlalchemy import func, select
from sqlalchemy.orm import Session, sessionmaker

from app.core.exceptions import AppError
from app.modules.contracts.repository import lock_contract
from app.modules.inspections import repository as repo
from app.modules.inspections import schemas as dto
from app.modules.inspections import service
from app.modules.inspections.models import Inspection, InspectionEvent, InspectionPhoto
from app.modules.media import service as media
from app.modules.media.cleanup import Result, run_batch
from app.modules.media.enums import UploadState
from tests.inspections.conftest import activate
from tests.inspections.helpers import attach, command
from tests.media.helpers import journal


@pytest.fixture
def setup(concurrent_auth_engine, assets, auth_settings):
    engine = concurrent_auth_engine
    with Session(engine) as db:
        s = activate(db, assets, auth_settings)
        return engine, s.owner.id, s.tenant.id, s.contract.id, dto.Create(room_ids=[s.room.id])


def race(engine, *calls):
    gate = Barrier(len(calls), timeout=15)

    def run(call):
        with Session(engine) as db:
            gate.wait()
            try:
                call(db)
                return 200
            except AppError as error:
                return error.status_code

    with ThreadPoolExecutor(len(calls)) as pool:
        return sorted(pool.map(run, calls))


def test_create_once(setup):
    engine, owner, _, cid, body = setup

    def create(db):
        return service.create(db, owner, cid, body)

    assert race(engine, create, create) == [200, 409]
    with Session(engine) as db:
        assert db.scalar(select(func.count()).select_from(Inspection)) == 1


@pytest.fixture
def started(setup):
    engine, owner, tenant, cid, body = setup
    with Session(engine) as db:
        obj = service.create(db, owner, cid, body)
        card = service.mutate(db, tenant, cid, obj.id, "START", dto.Command(expected_version=1))
        keys = list(repo.View(db, repo.get(db, tenant, cid, obj.id), tenant).tasks)
        return engine, card, keys


@pytest.mark.parametrize("same", [True, False])
def test_competing_uploads(started, assets, same):
    engine, card, keys = started
    with Session(engine) as db:
        one = command(db, card, keys[0])
        two = one if same else command(db, card, keys[1])
    result = race(engine, lambda db: attach(db, one, assets), lambda db: attach(db, two, assets))
    assert result == [200, 409] or (same and result == [200, 200])
    with Session(engine) as db:
        assert db.scalar(select(func.count()).select_from(InspectionPhoto)) == 1
        assert db.get(Inspection, card.id).version == 3


@pytest.mark.parametrize("action", ["checkout", "cancel", "delete", "cleanup", "submit", "replay"])
def test_pending(started, assets, action, monkeypatch):
    engine, card, keys = started
    storage = assets[0]
    owner, tenant, cid = card.requested_by_user_id, card.assigned_to_user_id, card.contract_id
    with Session(engine) as db:
        first = attach(db, command(db, card, keys[0]), assets)
        card.version = 3
        cmd = command(db, card, keys[1])
    waiting, release = Event(), Event()
    reserve, put = media._reserve, storage.put

    def pause():
        waiting.set()
        assert release.wait(30)

    def delayed_put(*args, **kwargs):
        pause()
        return put(*args, **kwargs)

    def delayed_reserve(db, request, *args):
        if request is cmd:
            pause()
        return reserve(db, request, *args)

    if action == "replay":
        monkeypatch.setattr(media, "_reserve", delayed_reserve)
    else:
        monkeypatch.setattr(storage, "put", delayed_put)

    def worker():
        with Session(engine) as db:
            try:
                return attach(db, cmd, assets)
            except AppError as error:
                return error.code

    with ThreadPoolExecutor(1) as pool:
        future = pool.submit(worker)
        try:
            assert waiting.wait(15)
            with Session(engine) as db:
                if action == "checkout":
                    # Транзакционный переход этапа 7.3 с тем же корневым захватом.
                    lock_contract(db, cid).lifecycle_status = "CHECKOUT"
                    db.commit()
                elif action == "cancel":
                    service.mutate(db, owner, cid, card.id, "CANCEL",
                                   dto.Cancel(expected_version=3, reason="Перенос"))
                elif action == "delete":
                    service.mutate(db, tenant, cid, card.id, "DELETE",
                                   dto.Command(expected_version=3), keys[0], first.photo.id)
                elif action == "cleanup":
                    entry = journal(db, cmd.client_id)
                    entry.lease_until = func.clock_timestamp()
                    db.commit()
                    run_batch(sessionmaker(engine), storage, assets[2], 10)
                elif action == "replay":
                    other = command(db, card, keys[1])
                    other.fields.client_upload_id = cmd.client_id
                    saved = attach(db, other, assets)
                    service.mutate(db, tenant, cid, card.id, "SUBMIT",
                                   dto.Command(expected_version=4))
                else:
                    with pytest.raises(service.NotReady):
                        service.mutate(db, tenant, cid, card.id, "SUBMIT",
                                       dto.Command(expected_version=3))
        finally:
            release.set()
        result = future.result(timeout=20)
    with Session(engine) as db:
        entry = journal(db, cmd.client_id)
        if action in ("replay", "submit"):
            assert entry.state == "READY" and result.inspection_version == 4
            if action == "replay":
                assert result == saved
            key = entry.storage_key
            entry.state = UploadState.CLEANUP_PENDING
            entry.next_cleanup_at = func.clock_timestamp()
            db.commit()
            assert run_batch(sessionmaker(engine), storage, assets[2], 10)[Result.BLOCKED] == 1
            assert storage.exists(key)
        else:
            assert isinstance(result, str)
            assert db.get(InspectionPhoto, entry.media_id) is None
            assert entry.state != "READY"


@pytest.mark.parametrize("action", ["assess", "retake", "cancel", "checkout"])
def test_competing_decisions(started, assets, action):
    engine, card, keys = started
    owner, tenant, cid = card.requested_by_user_id, card.assigned_to_user_id, card.contract_id
    with Session(engine) as db:
        photos = []
        for key in keys:
            photos.append(attach(db, command(db, card, key), assets).photo)
            card.version += 1
        service.mutate(db, tenant, cid, card.id, "SUBMIT", dto.Command(expected_version=4))
        for index, key in enumerate(keys):
            service.mutate(db, owner, cid, card.id, "ASSESS", dto.Assessment(
                expected_version=5 + index, photo_id=photos[index].id, note="Видно",
                comparison_status="CURRENT_ONLY" if index else "NO_CHANGE", findings=[],
            ), key)

    def decide(db):
        if action == "assess":
            return service.mutate(db, owner, cid, card.id, "ASSESS", dto.Assessment(
                expected_version=7, photo_id=photos[0].id, comparison_status="NO_CHANGE",
                findings=[],
            ), keys[0])
        return service.mutate(db, owner, cid, card.id, "COMPLETE", dto.Complete(
            expected_version=7,
        ))

    def compete(db):
        if action == "checkout":
            lock_contract(db, cid).lifecycle_status = "CHECKOUT"
            db.commit()
        elif action == "cancel":
            service.mutate(db, owner, cid, card.id, "CANCEL",
                           dto.Cancel(expected_version=7, reason="Перенос"))
        else:
            service.mutate(db, owner, cid, card.id, "RETAKE", dto.Retake(
                expected_version=7, reason="Ближе", task_ids=[keys[0]],
            ))

    result = race(engine, decide, compete)
    assert result == [200, 409] or (action == "checkout" and result == [200, 200])
    with Session(engine) as db:
        obj = db.get(Inspection, card.id)
        assert obj.version == (7 if action == "checkout" and 409 in result else 8)
        assert bool(obj.report_snapshot) == (obj.status == "COMPLETED")
        assert db.scalar(select(func.count()).select_from(InspectionEvent).where(
            InspectionEvent.inspection_version == 8,
        )) <= 1
