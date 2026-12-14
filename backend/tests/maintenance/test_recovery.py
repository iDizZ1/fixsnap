"""Повтор готовой загрузки, отказ хранилища и конкуренция команд."""

from concurrent.futures import ThreadPoolExecutor
from threading import Barrier, Event

import pytest
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.exceptions import AppError, ServiceUnavailableError
from app.modules.maintenance import history, service
from app.modules.maintenance import schemas as dto
from app.modules.maintenance.enums import Action
from app.modules.maintenance.models import MaintenanceEvent, MaintenancePhoto, MaintenanceRequest
from app.modules.media import service as media
from app.modules.media.enums import UploadState
from tests.maintenance import test_postgres
from tests.maintenance.helpers import args, attach, draft, operation
from tests.media.helpers import journal

committed = test_postgres.committed


@pytest.mark.parametrize("response", ["CALL_TECHNICIAN", "SELF_REPAIR_COMPENSATED", "NOT_MY_CASE"])
def test_owner_decisions(db_session, active, assets, response):
    db = db_session
    ticket = draft(db, active)
    attach(db, operation(ticket), assets)
    service.mutate(db, *args(ticket), Action.SUBMIT, dto.ChooseOption(
        expected_version=2, repair_option="NOTIFY_OWNER",
    ))
    result = service.mutate(db, *args(ticket, active.owner.id), Action.RESPOND, dto.Respond(
        expected_version=3, owner_response=response, comment="Ответ",
    ))
    if response == "NOT_MY_CASE":
        assert result.status == "OPEN"
        result = service.mutate(db, *args(ticket), Action.CHOOSE_OPTION, dto.ChooseOption(
            expected_version=4, repair_option="RECORD_ONLY",
        ))
        assert result.result_kind == "RECORDED_ONLY"
        page = history.list_item_observations(
            db, active.owner.id, ticket.contract_id, ticket.inventory_item_id, dto.Pagination(),
        )
        assert [o.kind for o in page.items] == ["ISSUE_REPORTED"]
    else:
        assert result.status == "IN_PROGRESS"


def test_replay_racing_publication(committed, assets, monkeypatch):
    engine, ticket = committed
    cmd = operation(ticket)
    waiting, release = Event(), Event()
    reserve = media._reserve

    def pause(db, request, *a):
        if request is cmd:
            waiting.set()
            assert release.wait(20)
        return reserve(db, request, *a)

    def upload():
        with Session(engine) as db:
            return attach(db, cmd, assets)

    monkeypatch.setattr(media, "_reserve", pause)
    with ThreadPoolExecutor(1) as pool:
        future = pool.submit(upload)
        try:
            assert waiting.wait(15)
            with Session(engine) as db:
                saved = attach(db, operation(ticket, client=cmd.client_id), assets)
                service.mutate(db, *args(ticket), Action.SUBMIT, dto.ChooseOption(
                    expected_version=2, repair_option="RECORD_ONLY",
                ))
        finally:
            release.set()
        assert future.result(timeout=15) == saved
    with Session(engine) as db:
        assert db.scalar(select(func.count()).select_from(MaintenancePhoto)) == 1
        assert db.get(MaintenanceRequest, ticket.id).version == 3


def test_rollback_and_failed_storage(committed, assets, monkeypatch):
    engine, ticket = committed
    cmd = operation(ticket)

    def fail(*args, **kwargs):
        raise OSError("Ошибка записи")

    with monkeypatch.context() as patch, Session(engine) as db:
        patch.setattr(assets[0], "put", fail)
        with pytest.raises(ServiceUnavailableError):
            attach(db, cmd, assets)
    with Session(engine) as db:
        assert journal(db, cmd.client_id).state == UploadState.CLEANUP_PENDING
        assert db.get(MaintenanceRequest, ticket.id).version == 1
        saved = attach(db, operation(ticket), assets)
        monkeypatch.setattr(db, "commit", fail)
        with pytest.raises(OSError):
            service.mutate(db, *args(ticket), Action.CANCEL, dto.Command(expected_version=2))
    with Session(engine) as db:
        assert db.get(MaintenanceRequest, ticket.id).version == 2
        assert assets[0].exists(db.get(MaintenancePhoto, saved.photo.id).storage_key)
        assert not assets[0].delete_keys


def test_competing_close_and_comment(committed, assets):
    engine, ticket = committed
    with Session(engine) as db:
        attach(db, operation(ticket), assets)
        started = service.mutate(db, *args(ticket), Action.SUBMIT, dto.ChooseOption(
            expected_version=2, repair_option="SELF_REPAIR",
        ))
        attach(db, operation(started, "AFTER"), assets)
        service.mutate(db, *args(ticket), Action.RESOLVE, dto.Resolve(
            expected_version=4, result_kind="REPAIRED", result_condition="GOOD",
            resolution_text="Работает",
        ))
    gate = Barrier(2, timeout=15)

    def run(action):
        with Session(engine) as db:
            gate.wait()
            body = (dto.Close(expected_version=5) if action == Action.CLOSE
                    else dto.AddComment(expected_version=5, comment="Проверено"))
            try:
                return service.mutate(db, *args(ticket), action, body).version
            except AppError as exc:
                return exc.status_code

    with ThreadPoolExecutor(2) as pool:
        assert set(pool.map(run, [Action.COMMENT, Action.CLOSE])) == {6, 409}
    with Session(engine) as db:
        assert sorted(db.scalars(select(MaintenanceEvent.request_version))) == list(range(1, 7))
