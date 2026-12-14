"""Настоящие фиксации, отдельные соединения и управляемые окна гонок."""

from concurrent.futures import ThreadPoolExecutor
from threading import Barrier, Event

import pytest
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError, OperationalError
from sqlalchemy.orm import Session, sessionmaker

from app.core.exceptions import AppError, ServiceUnavailableError
from app.modules.contracts.enums import ContractStatus
from app.modules.contracts.repository import lock_contract
from app.modules.maintenance import schemas as dto
from app.modules.maintenance import service
from app.modules.maintenance.enums import Action
from app.modules.maintenance.models import MaintenanceEvent, MaintenancePhoto, MaintenanceRequest
from app.modules.media.cleanup import Result, run_batch
from app.modules.media.enums import UploadState
from app.modules.media.exceptions import UploadInProgressError
from tests.acts.helpers import prepare_ready_act, sign
from tests.inventory.helpers import make_scenario
from tests.maintenance.helpers import args, attach, draft, operation
from tests.media.helpers import journal


@pytest.fixture
def committed(concurrent_auth_engine, assets, auth_settings):
    engine = concurrent_auth_engine
    with Session(engine) as db:
        scenario = make_scenario(db)
        act = prepare_ready_act(db, scenario, *assets).act
        for actor in (scenario.owner, scenario.tenant):
            sign(db, actor.id, scenario.contract.id, act, auth_settings)
        return engine, draft(db, scenario)


def test_concurrent_edits(committed):
    engine, ticket = committed
    gate = Barrier(2, timeout=15)

    def edit(text):
        with Session(engine) as db:
            gate.wait()
            try:
                return service.mutate(db, *args(ticket), Action.EDIT_DRAFT, dto.UpdateDraft(
                    expected_version=1, description=text,
                )).version
            except AppError as error:
                return error.code

    with ThreadPoolExecutor(2) as pool:
        assert set(pool.map(edit, ["Первый", "Второй"])) == {2, "MAINTENANCE_VERSION_CONFLICT"}
    with Session(engine) as db:
        assert sorted(db.scalars(select(MaintenanceEvent.request_version))) == [1, 2]


@pytest.mark.parametrize("action", ["cancel", "checkout", "submit", "resolve", "quota"])
def test_inflight_finalization(committed, assets, monkeypatch, action):
    engine, ticket = committed
    storage = assets[0]
    with Session(engine) as db:
        if action in ("submit", "resolve", "quota"):
            attach(db, operation(ticket), assets)
            ticket = service.read(db, *args(ticket))
        if action == "resolve":
            ticket = service.mutate(db, *args(ticket), Action.SUBMIT, dto.ChooseOption(
                expected_version=2, repair_option="SELF_REPAIR",
            ))
            attach(db, operation(ticket, "AFTER"), assets)
            ticket = service.read(db, *args(ticket))
    cmd = operation(ticket, "AFTER" if action == "resolve" else "BEFORE")
    entered, release = Event(), Event()
    put = storage.put

    def paused(*a, **kw):
        entered.set()
        assert release.wait(20)
        return put(*a, **kw)

    def worker():
        with Session(engine) as db:
            try:
                return attach(db, cmd, assets)
            except AppError as error:
                return error.code

    monkeypatch.setattr(storage, "put", paused)
    with ThreadPoolExecutor(1) as pool:
        future = pool.submit(worker)
        try:
            assert entered.wait(15)
            with Session(engine) as db:
                with pytest.raises(UploadInProgressError):
                    attach(db, cmd, assets)
                if action == "checkout":
                    # Имитация этапа 7.3 с тем же корневым захватом договора.
                    contract = lock_contract(db, ticket.contract_id)
                    contract.lifecycle_status = ContractStatus.CHECKOUT
                    db.commit()
                elif action == "cancel":
                    service.mutate(db, *args(ticket), Action.CANCEL,
                                   dto.Command(expected_version=1))
                elif action == "submit":
                    service.mutate(db, *args(ticket), Action.SUBMIT, dto.ChooseOption(
                        expected_version=2, repair_option="RECORD_ONLY",
                    ))
                elif action == "resolve":
                    service.mutate(db, *args(ticket), Action.RESOLVE, dto.Resolve(
                        expected_version=4, result_kind="REPAIRED",
                        result_condition="GOOD", resolution_text="Работает",
                    ))
                else:
                    monkeypatch.setattr(storage, "put", put)
                    attach(db, operation(ticket), assets)
        finally:
            release.set()
        expected = "MAINTENANCE_VERSION_CONFLICT" if action == "quota" else "INVALID_STATE"
        assert future.result(timeout=15) == expected
    with Session(engine) as db:
        entry = journal(db, cmd.client_id)
        assert entry.state == UploadState.CLEANUP_PENDING
        assert db.get(MaintenancePhoto, entry.media_id) is None


@pytest.mark.parametrize("persist", [True, False])
def test_uncertain_commit(committed, assets, persist):
    engine, ticket = committed
    cmd = operation(ticket)

    class LostReply(Session):
        commits = 0

        def commit(self):
            self.commits += 1
            if self.commits == 2:
                if persist:
                    super().commit()
                raise OperationalError(None, None, RuntimeError("Нет ответа"))
            return super().commit()

    with LostReply(engine) as db:
        if persist:
            assert attach(db, cmd, assets).request_version == 2
        else:
            with pytest.raises(ServiceUnavailableError):
                attach(db, cmd, assets)
    with Session(engine) as db:
        assert db.get(MaintenanceRequest, ticket.id).version == 1 + persist
        entry = journal(db, cmd.client_id)
        assert entry.state == (UploadState.READY if persist else UploadState.CLEANUP_PENDING)
        key = entry.storage_key
        if persist:
            entry.state = UploadState.CLEANUP_PENDING
            entry.next_cleanup_at = func.clock_timestamp()
            db.commit()
    results = run_batch(sessionmaker(engine), assets[0], assets[2], 10)
    assert results[Result.BLOCKED if persist else Result.DELETED] == 1
    assert assets[0].exists(key) == persist


def test_named_constraints(committed, assets):
    engine, ticket = committed
    with Session(engine) as db:
        result = attach(db, operation(ticket), assets)
        with pytest.raises(IntegrityError) as failure, db.begin_nested():
            db.get(MaintenancePhoto, result.photo.id).storage_key = "wrong"
            db.flush()
        assert failure.value.orig.diag.constraint_name == "fk_maintenance_photos_upload"
        with pytest.raises(IntegrityError) as failure, db.begin_nested():
            db.add(MaintenanceEvent(
                request_id=ticket.id, actor_id=ticket.created_by_user_id, request_version=2,
                event_type="DRAFT_UPDATED", from_status="DRAFT", to_status="DRAFT",
                payload={}, created_at=func.clock_timestamp(),
            ))
            db.flush()
        name = failure.value.orig.diag.constraint_name
        assert name == "uq_maintenance_events_request_id_request_version"
