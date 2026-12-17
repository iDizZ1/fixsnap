"""Гонки в отдельных транзакциях реального PostgreSQL."""

from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from io import BytesIO
from threading import Barrier, Event
from types import SimpleNamespace
from uuid import uuid4

import pytest
from alembic.config import Config
from sqlalchemy import MetaData, Table, func, select
from sqlalchemy.exc import DBAPIError, OperationalError
from sqlalchemy.orm import Session, sessionmaker

from alembic import command
from app.core.config import BACKEND_DIR
from app.core.exceptions import AppError, ServiceUnavailableError
from app.modules.acts import schemas as acts_dto
from app.modules.acts import signing
from app.modules.acts.models import ActRevision, SignatureChallenge
from app.modules.checkout import acts, schemas, state, uploads
from app.modules.checkout.models import Checkout, CheckoutEvent, CheckoutPhoto
from app.modules.checkout.router import _change
from app.modules.contracts.models import Contract
from app.modules.maintenance.models import ItemObservation
from app.modules.media import service
from app.modules.media.cleanup import Result, run_batch
from tests.acts.helpers import issue, prepare_ready_act, sign
from tests.inspections.conftest import activate
from tests.inventory.helpers import make_contract, make_item, make_room, make_user
from tests.media.helpers import journal, jpeg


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


@pytest.fixture
def assets(storage, storage_settings, media_settings):
    return storage, storage_settings, media_settings


@pytest.fixture
def scheduled(concurrent_auth_engine, assets, auth_settings):
    engine = concurrent_auth_engine
    with Session(engine) as db:
        first = activate(db, assets, auth_settings)
        owner, tenant, cid = first.owner.id, first.tenant.id, first.contract.id
        today = state.load(db, owner, cid).today
        _change(db, owner, cid, "RESCHEDULE", schemas.Schedule(
            expected_version=0, planned_checkout_on=today, reason="Перенос",
        ))
        return engine, owner, tenant, cid


def test_start(scheduled):
    engine, owner, tenant, cid = scheduled
    body = schemas.Start(expected_version=1)
    assert race(engine, lambda db: _change(db, owner, cid, "START", body),
                lambda db: _change(db, tenant, cid, "START", body)) == [200, 409]
    with Session(engine) as db:
        checkout = state.load(db, owner, cid)
        assert len(checkout.tasks) == 4 and checkout.obj.version == 2
        assert len(checkout.rows(CheckoutEvent, CheckoutEvent.checkout_version)) == 2


def capture(db, actor, cid, task, version):
    target = uploads.resolve(db, actor, cid, task.id, None)
    fields = schemas.Capture(
        client_upload_id=uuid4(), source="CAMERA", expected_version=version,
        capture_kind="REPEAT" if task.reference_photo else "CONTEXT", capture_note="Вид",
    )
    return uploads.Upload(actor, *target, None, fields)


def send(db, cmd, assets):
    storage, config, media = assets
    return service.upload(db, cmd, BytesIO(jpeg()), "image/jpeg", media, config, lambda: storage)


@pytest.fixture
def started(scheduled):
    engine, owner, _, cid = scheduled
    with Session(engine) as db:
        _change(db, owner, cid, "START", schemas.Start(expected_version=1))
    return scheduled


@pytest.mark.parametrize("same", [False, True])
def test_capture_race(started, assets, same):
    engine, owner, _, cid = started
    with Session(engine) as db:
        task = next(iter(state.load(db, owner, cid).tasks.values()))
        one = capture(db, owner, cid, task, 2)
        two = capture(db, owner, cid, task, 2)
        if same:
            two.fields.client_upload_id = one.client_id
    result = race(engine, lambda db: send(db, one, assets), lambda db: send(db, two, assets))
    assert result == [200, 409] or (same and result == [200, 200])
    with Session(engine) as db:
        assert db.scalar(select(Checkout.version)) == 3
        assert db.scalar(select(func.count()).select_from(CheckoutPhoto)) == 1


@pytest.fixture
def submitted(started, assets):
    engine, owner, tenant, cid = started
    with Session(engine) as db:
        tasks = state.load(db, owner, cid).tasks
        for index, task in enumerate(tasks.values()):
            cmd = capture(db, tenant, cid, task, index + 2)
            send(db, cmd, assets)
        _change(db, tenant, cid, "SUBMIT", schemas.Command(expected_version=6))
    return started


def test_proposal_race(submitted):
    engine, owner, tenant, cid = submitted
    with Session(engine) as db:
        task = next(iter(state.load(db, owner, cid).tasks))
        data = _change(db, tenant, cid, "FINDING", schemas.Finding(
            expected_version=7, description="Скол",
        ), task_id=task)
        key = data["finding"]["id"]
        proposal = schemas.Proposal(expected_version=8, classification="DAMAGE",
                                    deduction_minor=200, comment="Скол")
        previous = _change(db, owner, cid, "PROPOSAL", proposal, finding_id=key)
        event = previous["finding"]["proposal_event_id"]
    updated = proposal.model_copy(update=dict(expected_version=9, deduction_minor=100,
                                              change_reason="Скидка"))
    reply = schemas.Response(expected_version=9, proposal_event_id=event, decision="AGREE")
    assert race(engine,
                lambda db: _change(db, owner, cid, "PROPOSAL", updated, finding_id=key),
                lambda db: _change(db, tenant, cid, "RESPOND", reply, finding_id=key)) == [200, 409]
    with Session(engine) as db:
        current = state.load(db, owner, cid)
        finding = current.findings[key]
        assert current.obj.version == 10
        expected = 200 if finding.state == "AGREED" else 100
        assert finding.owner_position["deduction_minor"] == expected


@pytest.fixture
def ready(submitted, auth_settings):
    engine, owner, tenant, cid = submitted
    with Session(engine) as db:
        tasks = state.load(db, owner, cid).tasks
        version = 7
        for task in tasks.values():
            for actor in (owner, tenant):
                _change(db, actor, cid, "REVIEWED", schemas.Review(
                    expected_version=version, comment="Проверено",
                    result="NO_CHANGE" if task.reference_photo else "CURRENT_ONLY",
                ), task_id=task.id)
                version += 1
        cmd = schemas.Command(expected_version=version)
        act = acts.prepare(db, owner, cid, cmd).act
        assert acts.prepare(db, owner, cid, cmd).act.id == act.id
        for row in db.scalars(select(SignatureChallenge)):
            row.created_at -= timedelta(seconds=auth_settings.otp_resend_seconds + 1)
        db.commit()
        codes = [issue(db, actor, cid, act, auth_settings) for actor in (owner, tenant)]
        return engine, owner, tenant, cid, act, codes


@pytest.mark.parametrize("action", ["both", "revoke", "retake", "same"])
def test_signature_races(ready, auth_settings, action):
    engine, owner, tenant, cid, act, codes = ready

    def first(db):
        sign(db, owner, cid, act, auth_settings, codes[0])

    def second(db):
        sign(db, tenant, cid, act, auth_settings, codes[1])

    with Session(engine) as db:
        task = next(iter(state.load(db, owner, cid).tasks))
        if action == "revoke":
            first(db)

    def revoke(db):
        signing.revoke_first_signature(db, owner, cid, act.id,
                                       acts_dto.RevisionCommand(expected_sha256=act.sha256))

    def retake(db):
        _change(db, tenant, cid, "RETAKE", schemas.Retake(
            expected_version=15, task_ids=[task], reason="Темно",
        ))

    calls = dict(both=(first, second), same=(first, first), revoke=(second, revoke),
                 retake=(first, retake))
    result = race(engine, *calls[action])
    assert result == ([200, 200] if action == "both" else [200, 409])
    with Session(engine) as db:
        row = db.get(ActRevision, act.id)
        archived = db.get(Contract, cid).lifecycle_status == "ARCHIVED"
        assert archived == (row.state == "SIGNED")
        assert row.sha256 == act.sha256
        assert db.scalar(select(func.count()).select_from(ItemObservation)) == 2 * archived
        assert db.scalar(select(func.count()).select_from(CheckoutEvent).where(
            CheckoutEvent.event_type == "COMPLETED",
        )) == int(archived)


def test_turnover(ready, auth_settings, assets):
    engine, owner, tenant, cid, act, codes = ready
    with Session(engine) as db:
        sign(db, owner, cid, act, auth_settings, codes[0])
        first = db.get(Contract, cid)

        outsider = make_user(db, "+79990000405")
        second_tenant = make_user(db, "+79990000404")
        second_contract = make_contract(db, first.property, outsider, tenant=second_tenant)
        second_room = make_room(db, second_contract.inventory, outsider)
        second_item = make_item(db, second_room, outsider)
        other_room = make_room(db, second_contract.inventory, outsider, "Спальня")
        other_item = make_item(db, other_room, outsider)
        second = SimpleNamespace(property=first.property, outsider=outsider,
                          owner=outsider, tenant=second_tenant,
                         contract=second_contract, inventory=second_contract.inventory,
                         room=second_room, item=second_item, other_room=other_room,
                         other_item=other_item)

        other = prepare_ready_act(db, second, *assets).act
        other_cid, other_tenant = second.contract.id, second.tenant.id
        sign(db, outsider.id, other_cid, other, auth_settings)
        body = issue(db, other_tenant, other_cid, other, auth_settings)

    def archive(db):
        sign(db, tenant, cid, act, auth_settings, codes[1])

    def promote(db):
        sign(db, other_tenant, other_cid, other, auth_settings, body)

    result = race(engine, archive, promote)
    assert result in ([200, 200], [200, 409])
    with Session(engine) as db:
        assert db.get(Contract, cid).lifecycle_status == "ARCHIVED"
        if 409 in result:
            promote(db)
        assert db.get(Contract, other_cid).lifecycle_status == "ACTIVE"


@pytest.mark.usefixtures("before_documents")
def test_migration(concurrent_auth_engine, assets, auth_settings):
    engine = concurrent_auth_engine
    with Session(engine) as db:
        scenario = activate(db, assets, auth_settings)
        cid, owner = scenario.contract.id, scenario.owner.id
        digest = db.scalar(select(ActRevision.sha256))
    config = Config(str(BACKEND_DIR / "alembic.ini"))
    with engine.begin() as connection:
        config.attributes["connection"] = connection
        command.downgrade(config, "0008_inspections")
        table = Table("act_revisions", MetaData(), autoload_with=connection)
        assert "checkout_id" not in table.c
        assert connection.scalar(select(table.c.sha256)) == digest
        command.upgrade(config, "0009_checkout")
        command.upgrade(config, "head")
        command.check(config)
    with Session(engine) as db:
        _change(db, owner, cid, "RESCHEDULE", schemas.Schedule(
            expected_version=0, planned_checkout_on=state.load(db, owner, cid).today, reason="План",
        ))
    with pytest.raises(DBAPIError, match="Нельзя удалить историю выезда"):
        with engine.begin() as connection:
            config.attributes["connection"] = connection
            command.downgrade(config, "0008_inspections")


def test_rollback_second_signature(ready, auth_settings, monkeypatch):
    engine, owner, tenant, cid, act, codes = ready
    with Session(engine) as db:
        sign(db, owner, cid, act, auth_settings, codes[0])

    def broken(**kwargs):
        raise RuntimeError("Сбой записи наблюдения")

    with monkeypatch.context() as patch, Session(engine) as db:
        patch.setattr(acts, "ItemObservation", broken)
        with pytest.raises(RuntimeError, match="Сбой записи"):
            sign(db, tenant, cid, act, auth_settings, codes[1])
    with Session(engine) as db:
        assert db.get(Contract, cid).lifecycle_status == "CHECKOUT"
        assert db.scalar(select(Checkout.version)) == 15
        assert db.get(SignatureChallenge, codes[1].challenge_id).consumed_at is None
        assert sign(db, tenant, cid, act, auth_settings, codes[1]).lifecycle_status == "ARCHIVED"


def test_replay_across_retake(started, assets, monkeypatch):
    engine, owner, tenant, cid = started
    waiting, resume = Event(), Event()
    with Session(engine) as db:
        tasks = list(state.load(db, owner, cid).tasks.values())
        first = capture(db, tenant, cid, tasks[0], 2)
        other = capture(db, tenant, cid, tasks[0], 2)
        other.fields.client_upload_id = first.client_id

    reserve = service._reserve

    def delayed(db, request, *args):
        if request is first:
            waiting.set()
            assert resume.wait(30)
        return reserve(db, request, *args)

    def worker():
        with Session(engine) as db:
            return send(db, first, assets)

    monkeypatch.setattr(service, "_reserve", delayed)
    with ThreadPoolExecutor(1) as pool:
        future = pool.submit(worker)
        try:
            assert waiting.wait(15)
            with Session(engine) as db:
                saved = send(db, other, assets)
                for index, task in enumerate(list(state.load(db, tenant, cid).tasks.values())[1:]):
                    send(db, capture(db, tenant, cid, task, index + 3), assets)
                _change(db, owner, cid, "SUBMIT", schemas.Command(expected_version=6))
                _change(db, owner, cid, "RETAKE", schemas.Retake(
                    expected_version=7, task_ids=[first.task_id], reason="Темно",
                ))
        finally:
            resume.set()
        assert future.result(timeout=15) == saved
    with Session(engine) as db:
        assert db.scalar(select(Checkout.version)) == 8
        entry = journal(db, first.client_id)
        key = entry.storage_key
        entry.state = "CLEANUP_PENDING"
        entry.next_cleanup_at = func.clock_timestamp()
        db.commit()
        assert run_batch(sessionmaker(engine), assets[0], assets[2], 10)[Result.BLOCKED] == 1
        assert assets[0].exists(key)


def test_cleanup_fences_late_photo(started, assets, monkeypatch):
    engine, owner, _, cid = started
    with Session(engine) as db:
        task = next(iter(state.load(db, owner, cid).tasks.values()))
        cmd = capture(db, owner, cid, task, 2)
    put = assets[0].put

    def delayed(*args, **kwargs):
        with Session(engine) as db:
            entry = journal(db, cmd.client_id)
            entry.lease_until = func.clock_timestamp()
            db.commit()
        run_batch(sessionmaker(engine), assets[0], assets[2], 10)
        return put(*args, **kwargs)

    monkeypatch.setattr(assets[0], "put", delayed)
    with Session(engine) as db, pytest.raises(AppError):
        send(db, cmd, assets)
    with Session(engine) as db:
        assert db.scalar(select(Checkout.version)) == 2
        assert db.scalar(select(CheckoutPhoto.id)) is None
        assert journal(db, cmd.client_id).state != "READY"


@pytest.mark.parametrize("stage,persist", [(1, True), (1, False), (2, True), (2, False)])
def test_unknown_commit(started, assets, stage, persist):
    engine, owner, _, cid = started
    with Session(engine) as db:
        task = next(iter(state.load(db, owner, cid).tasks.values()))
        cmd = capture(db, owner, cid, task, 2)

    class LostReply(Session):
        commits = 0

        def commit(self):
            self.commits += 1
            if self.commits == stage:
                if persist:
                    super().commit()
                raise OperationalError(None, None, RuntimeError("Нет подтверждения"))
            return super().commit()

    with LostReply(engine) as db:
        if persist:
            assert send(db, cmd, assets)["checkout_version"] == 3
        else:
            with pytest.raises(ServiceUnavailableError):
                send(db, cmd, assets)
    with Session(engine) as db:
        assert db.scalar(select(Checkout.version)) == 2 + persist
        assert db.scalar(select(func.count()).select_from(CheckoutPhoto)) == int(persist)
        if persist or stage == 2:
            assert journal(db, cmd.client_id).state == ("READY" if persist else "CLEANUP_PENDING")
