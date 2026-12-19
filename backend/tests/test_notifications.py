import os
import subprocess
import sys
from datetime import UTC, date, datetime, timedelta
from uuid import uuid4

import pytest
from sqlalchemy import delete, func, select, update
from sqlalchemy.orm import sessionmaker

from app.modules.checkout.router import _change
from app.modules.checkout.schemas import Schedule
from app.modules.contracts.enums import ContractRole
from app.modules.contracts.models import ContractParticipant
from app.modules.notifications import config, events, reminders, worker
from app.modules.notifications.events import EventType
from app.modules.notifications.models import NotificationDelivery as Delivery
from app.modules.notifications.models import NotificationEvent as Event
from app.modules.notifications.models import UserNotification as Card
from tests.acts.helpers import headers_for, prepare_ready_act, sign
from tests.inventory.helpers import make_scenario
from tests.media import conftest as media

storage = media.storage
storage_settings = media.storage_settings
media_settings = media.media_settings
BASE = "/api/v1/notifications"


def emit(db, scenario, key=None):
    return events.publish(
        db, EventType.INVITATION_ACCEPTED, scenario.contract.id, uuid4(),
        role=ContractRole.OWNER, actor_id=scenario.tenant.id, key=key,
    )


def test_inbox_atomic_deduplicated_and_private(db_session, auth_client, auth_settings):
    db = db_session
    scenario = make_scenario(db)
    db.commit()
    cid, owner, tenant = scenario.contract.id, scenario.owner.id, scenario.tenant.id
    outsider = scenario.outsider.id
    assert emit(db, scenario) == 1
    db.rollback()
    assert db.scalar(select(func.count()).select_from(Event)) == 0
    assert db.scalar(select(func.count()).select_from(Card)) == 0

    assert emit(db, scenario, "first") == 1
    assert emit(db, scenario, "first") == 0
    assert emit(db, scenario, "second") == 1
    db.commit()
    client, _ = auth_client
    own = headers_for(db, auth_settings, owner)
    other = headers_for(db, auth_settings, tenant)
    foreign = headers_for(db, auth_settings, outsider)
    for method, path in [
        ("GET", "/"), ("GET", "/unread-count"), ("POST", "/read-all"),
        ("POST", f"/{uuid4()}/read"),
    ]:
        response = client.request(method, BASE + path)
        assert response.status_code == 401
        assert "no-store" in response.headers["Cache-Control"]

    listed = client.get(BASE + "/", headers=own)
    assert "no-store" in listed.headers["Cache-Control"]
    items = listed.json()["items"]
    assert len(items) == 2
    assert items[0]["target"]["path"] == f"/api/v1/contracts/{cid}"
    page = client.get(BASE + "/", params={"limit": 1, "offset": 1}, headers=own).json()
    assert page == {"total": 2, "limit": 1, "offset": 1, "items": items[1:]}
    assert client.get(BASE + "/unread-count", headers=own).json() == {"unread_count": 2}
    path = f"{BASE}/{items[0]['id']}/read"
    for headers in (other, foreign):
        assert client.get(BASE + "/", headers=headers).json()["total"] == 0
        assert client.post(path, headers=headers).status_code == 404
    assert client.post(path, headers=own).status_code == 204
    first_read = client.get(BASE + "/", headers=own).json()["items"][0]["read_at"]
    assert first_read and client.post(path, headers=own).status_code == 204
    assert client.get(BASE + "/", headers=own).json()["items"][0]["read_at"] == first_read
    assert client.post(BASE + "/read-all", headers=own).status_code == 204
    assert client.post(BASE + "/read-all", headers=own).status_code == 204
    assert client.get(BASE + "/unread-count", headers=own).json() == {"unread_count": 0}

    db.execute(delete(ContractParticipant).where(
        ContractParticipant.contract_id == cid, ContractParticipant.user_id == owner,
    ))
    db.commit()
    assert client.get(BASE + "/", headers=own).json()["total"] == 0
    assert client.post(path, headers=own).status_code == 404


@pytest.fixture
def queued(concurrent_auth_engine, monkeypatch):
    monkeypatch.setattr(events, "stub_enabled", lambda: True)
    factory = sessionmaker(concurrent_auth_engine)
    with factory.begin() as db:
        scenario = make_scenario(db)
        assert emit(db, scenario) == 1
        db.flush()
        return factory, db.scalar(select(Delivery.id))


def test_worker_reclaims_expired_lease_and_fences_late_result(queued):
    factory, delivery_id = queued
    with factory.begin() as db:
        db.get(Delivery, delivery_id, with_for_update=True)
        assert worker.claim_next(factory) is None

    first = worker.claim_next(factory)
    assert first.id == delivery_id
    assert worker.claim_next(factory) is None
    with factory.begin() as db:
        db.get(Delivery, delivery_id).lease_until = datetime.now(UTC) - timedelta(seconds=1)
    second = worker.claim_next(factory)
    assert second.id == first.id and second.token != first.token
    assert worker.finish(factory, first, worker.Outcome.SIMULATED) == "LOST_CLAIM"
    assert worker.finish(factory, second, worker.Outcome.SIMULATED) == "SIMULATED"
    with factory() as db:
        assert db.get(Delivery, delivery_id).attempt_count == 2
        assert db.scalar(select(func.count()).select_from(Card)) == 1


def test_worker_retry_budget_and_manual_retry(queued):
    factory, delivery_id = queued

    def unavailable(_event_id):
        raise TimeoutError("секрет провайдера")

    for attempt in range(1, worker.ATTEMPT_LIMIT + 1):
        status = worker.run_one(factory, unavailable)
        with factory.begin() as db:
            delivery = db.get(Delivery, delivery_id)
            assert delivery.attempt_count == attempt
            assert delivery.last_error_code == "TEMPORARY_FAILURE"
            if attempt == worker.ATTEMPT_LIMIT:
                assert status == "FAILED" and delivery.next_attempt_at is None
            else:
                assert status == "RETRY_WAIT" and delivery.next_attempt_at > worker.clock(db)
                assert not worker.retry_failed(factory, delivery_id)
                delivery.next_attempt_at = worker.clock(db)

    assert worker.retry_failed(factory, delivery_id)
    assert not worker.retry_failed(factory, delivery_id)
    assert worker.run_one(factory, lambda _: worker.Outcome.PERMANENT_FAILURE) == "FAILED"
    assert worker.retry_failed(factory, delivery_id)
    assert worker.run_one(factory) == "SIMULATED"
    with factory() as db:
        assert db.get(Delivery, delivery_id).attempt_count == 1
        assert db.scalar(select(func.count()).select_from(Card)) == 1


def test_worker_cancels_when_recipient_loses_access(queued):
    factory, _ = queued
    with factory.begin() as db:
        event = db.scalar(select(Event))
        db.execute(delete(ContractParticipant).where(
            ContractParticipant.contract_id == event.contract_id,
            ContractParticipant.user_id == event.recipient_user_id,
        ))

    called = []
    assert worker.run_one(factory, called.append) == "CANCELLED"
    assert not called


def test_stub_is_explicit_and_local(monkeypatch):
    config.stub_enabled.cache_clear()
    try:
        monkeypatch.setenv("AUTH_ENV", "development")
        monkeypatch.setenv("AUTH_ALLOW_FAKE_OTP_IN_PRODUCTION", "false")
        monkeypatch.setenv("NOTIFICATIONS_STUB_ENABLED", "false")
        assert not config.stub_enabled()
        config.stub_enabled.cache_clear()
        monkeypatch.setenv("NOTIFICATIONS_STUB_ENABLED", "true")
        assert config.stub_enabled()
        config.stub_enabled.cache_clear()
        monkeypatch.setenv("AUTH_ENV", "production")
        assert not config.stub_enabled()
        config.stub_enabled.cache_clear()
        monkeypatch.setenv("AUTH_ALLOW_FAKE_OTP_IN_PRODUCTION", "true")
        assert config.stub_enabled()
    finally:
        config.stub_enabled.cache_clear()


def test_review_and_act_notify_from_domain_transactions(
    db_session, storage, storage_settings, media_settings, auth_settings,
):
    db = db_session
    scenario = make_scenario(db)
    db.commit()
    act = prepare_ready_act(db, scenario, storage, storage_settings, media_settings).act
    cid, owner, tenant = scenario.contract.id, scenario.owner.id, scenario.tenant.id
    rows = set(db.execute(select(Event.event_type, Event.recipient_user_id)))
    assert rows == {
        (EventType.INVENTORY_SUBMITTED, tenant), (EventType.ACT_READY_FOR_SIGNATURE, tenant),
    }
    sign(db, owner, cid, act, auth_settings)
    assert db.scalar(select(Event.id).where(Event.event_type == EventType.ACT_SIGNED)) is None
    sign(db, tenant, cid, act, auth_settings)
    rows = set(db.scalars(select(Event.recipient_user_id).where(
        Event.event_type == EventType.ACT_SIGNED,
    )))
    assert rows == {owner, tenant}
    assert db.scalar(select(Event.id).where(Event.event_type == EventType.PDF_READY)) is None
    assert db.scalar(select(Delivery.id).limit(1)) is None


def test_reminder_uses_local_day_and_is_deduplicated(
    concurrent_auth_engine, storage, storage_settings, media_settings, auth_settings, monkeypatch,
):
    factory = sessionmaker(concurrent_auth_engine)
    with factory() as db:
        scenario = make_scenario(db)
        scenario.property.timezone = "Europe/Berlin"
        db.flush()
        cid, owner, tenant = scenario.contract.id, scenario.owner.id, scenario.tenant.id
        act = prepare_ready_act(db, scenario, storage, storage_settings, media_settings).act
        sign(db, owner, cid, act, auth_settings)
        sign(db, tenant, cid, act, auth_settings)
        assert reminders.due_key(db, cid, datetime(2027, 12, 8, 23, tzinfo=UTC)) == (
            f"{cid}:2027-12-09"
        )
        _change(db, owner, cid, "RESCHEDULE", Schedule(
            expected_version=0, planned_checkout_on=date(2027, 11, 3), reason="Перенос",
        ))
        assert reminders.due_key(db, cid, datetime(2027, 12, 8, 23, tzinfo=UTC)) is None
    # Первые локальные сутки окна начинаются до перевода часов.
    original = reminders.due_key
    monkeypatch.setattr(reminders, "due_key", lambda db, cid, _: original(
        db, cid, datetime(2027, 10, 30, 22, tzinfo=UTC),
    ))
    with factory() as db:
        assert original(db, cid, datetime(2027, 10, 30, 21, 59, tzinfo=UTC)) is None
    assert reminders.enqueue_due(factory, batch_size=1) == 2
    assert reminders.enqueue_due(factory, batch_size=1) == 0
    with factory() as db:
        reminders_found = db.scalars(select(Event).where(
            Event.event_type == EventType.CHECKOUT_REMINDER,
        )).all()
        assert {event.recipient_user_id for event in reminders_found} == {owner, tenant}
        assert {event.idempotency_key for event in reminders_found} == {f"{cid}:2027-10-31"}


def test_explicit_stub_cli(queued):
    factory, delivery_id = queued
    with factory() as db:
        schema = db.scalar(select(func.current_schema()))
        url = db.get_bind().url.update_query_dict({"options": f"-csearch_path={schema}"})
    env = {
        **os.environ, "DATABASE_URL": url.render_as_string(hide_password=False),
        "AUTH_ENV": "test", "NOTIFICATIONS_STUB_ENABLED": "true",
    }
    command = [sys.executable, "-m", "app.scripts.notification_worker", "--once"]
    denied = subprocess.run(command, env=env, capture_output=True, timeout=30, check=False)
    assert denied.returncode == 2
    result = subprocess.run(
        [*command, "--stub"], env=env, capture_output=True, timeout=30, check=False,
    )
    assert result.returncode == 0 and b"SIMULATED" in result.stderr
    with factory() as db:
        assert db.get(Delivery, delivery_id).status == "SIMULATED"


def test_worker_expired_last_attempt_goes_to_failed(queued):
    factory, delivery_id = queued
    with factory.begin() as db:
        db.execute(update(Delivery).values(attempt_count=worker.ATTEMPT_LIMIT - 1))
    assert worker.claim_next(factory) is not None
    with factory.begin() as db:
        db.get(Delivery, delivery_id).lease_until = datetime.now(UTC) - timedelta(seconds=1)
    assert worker.claim_next(factory) == "FAILED"
    with factory() as db:
        assert db.get(Delivery, delivery_id).last_error_code == "LEASE_EXPIRED"
