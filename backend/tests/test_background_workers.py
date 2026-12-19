import json
import os
import subprocess
import sys
from argparse import Namespace
from datetime import UTC, datetime, timedelta
from threading import Event

import pytest
from sqlalchemy import func, select
from sqlalchemy.orm import sessionmaker

from app.modules.auth.models import AuthRateLimit
from app.modules.contracts.models import Contract
from app.modules.invitations.config import InvitationSettings
from app.modules.invitations.enums import InvitationStatus
from app.modules.invitations.models import ContractInvitation
from app.modules.invitations.service import issue_invitation
from app.scripts import background_workers
from app.scripts.worker_jobs import get_metrics, run_batch
from tests.invitations.helpers import seed

COMMAND = [sys.executable, "-m", "app.scripts.background_workers"]


def test_auth_cleanup_is_bounded_and_skips_locked_records(concurrent_auth_engine):
    factory = sessionmaker(concurrent_auth_engine)
    now = datetime.now(UTC)
    old = now - timedelta(days=40)
    with factory.begin() as db:
        for number in range(3):
            db.add(AuthRateLimit(
                scope="SEND_IP", subject_hmac=bytes([number]) * 32,
                window_start=old, window_end=old + timedelta(hours=1),
            ))
        db.add(AuthRateLimit(
            scope="SEND_IP", subject_hmac=b"x" * 32,
            window_start=now, window_end=now + timedelta(hours=1),
        ))
    with factory.begin() as db:
        db.scalar(select(AuthRateLimit).where(AuthRateLimit.window_start == old)
                  .order_by(AuthRateLimit.id).limit(1).with_for_update())
        assert run_batch("auth-cleanup", factory, 1, None).counts["rate_limits"] == 1
        assert get_metrics("auth-cleanup", factory)["backlog"] == 2
    assert run_batch("auth-cleanup", factory, 1, None).counts["rate_limits"] == 1
    assert run_batch("auth-cleanup", factory, 1, None).counts["rate_limits"] == 1
    assert run_batch("auth-cleanup", factory, 1, None).counts["rate_limits"] == 0
    with factory() as db:
        assert db.scalars(select(AuthRateLimit)).one().subject_hmac == b"x" * 32


def test_invitation_expiration_skips_locked_contract(concurrent_auth_engine):
    factory = sessionmaker(concurrent_auth_engine)
    settings = InvitationSettings(code_hmac_secret="i" * 32, rate_limit_secret="r" * 32)
    with factory() as db:
        owner, recipient, _, first, second = seed(db)
        db.commit()
        for contract in (first, second):
            invitation = issue_invitation(
                db, settings, owner, contract.id, recipient_phone=recipient.phone_e164,
            )
            row = db.get(ContractInvitation, invitation.id)
            row.created_at -= timedelta(days=10)
            row.expires_at -= timedelta(days=10)
            db.commit()
        first_id = first.id
    with factory.begin() as db:
        db.get(Contract, first_id, with_for_update=True)
        assert run_batch("invitations", factory, 1, None).counts["expired"] == 1
        assert get_metrics("invitations", factory)["backlog"] == 1
    assert run_batch("invitations", factory, 1, None).counts["expired"] == 1
    assert run_batch("invitations", factory, 1, None).counts["expired"] == 0
    with factory() as db:
        assert list(db.scalars(select(ContractInvitation.status))) == [InvitationStatus.EXPIRED] * 2


def test_supervisor_deadline_stops_process(monkeypatch):
    popen = subprocess.Popen
    processes = []

    def spawn(_command, **kwargs):
        process = popen([sys.executable, "-c", "import time; time.sleep(60)"], **kwargs)
        processes.append(process)
        return process

    monkeypatch.setattr(background_workers, "Popen", spawn)
    args = Namespace(job="documents", stats=False, stub=False, timeout=1, limit=1)
    assert background_workers.run_child(args, Event(), None) == (None, "DEADLINE_EXCEEDED")
    assert processes[0].returncode is not None


@pytest.fixture
def worker_env(concurrent_auth_engine, tmp_path):
    with concurrent_auth_engine.connect() as db:
        schema = db.scalar(select(func.current_schema()))
        url = db.engine.url.update_query_dict({"options": f"-csearch_path={schema}"})
    return {
        **os.environ, "DATABASE_URL": url.render_as_string(hide_password=False),
        "STORAGE_BACKEND": "local", "STORAGE_LOCAL_ROOT": str(tmp_path),
        "AUTH_ENV": "test", "NOTIFICATIONS_STUB_ENABLED": "true",
    }


@pytest.mark.parametrize(
    ("job", "options", "metric"),
    [
        ("documents", [], "backlog"),
        ("notifications", ["--stub"], "backlog"),
        ("media-cleanup", [], "due"),
        ("document-cleanup", [], "blocked"),
        ("invitations", [], "backlog"),
        ("auth-cleanup", [], "backlog"),
        ("checkout-reminders", [], "active_contracts"),
    ],
)
def test_supervised_cli_once_and_stats(worker_env, job, options, metric):
    command = [*COMMAND, job, "--limit", "1", "--timeout", "25"]
    result = subprocess.run(
        [*command, "--once", *options], env=worker_env, capture_output=True,
        timeout=30, check=False,
    )
    assert result.returncode == 0, result.stderr
    batch = json.loads(result.stderr.splitlines()[-1])
    assert batch["event"] == "worker_batch" and batch["errors"] == 0
    assert batch["metrics"][metric] == 0
    stats = subprocess.run(
        [*command, "--stats"], env=worker_env, capture_output=True, timeout=30, check=False,
    )
    assert stats.returncode == 0, stats.stderr
    assert json.loads(stats.stdout)[metric] == 0


def test_poll_resumes_reminders_after_a_failed_batch(monkeypatch):
    stopped = Event()
    monkeypatch.setattr(background_workers, "Event", lambda: stopped)
    monkeypatch.setattr(background_workers.signal, "signal", lambda *_: None)
    calls = []

    def batch(_args, _stopped, cursor):
        calls.append(cursor)
        if len(calls) == 2:
            return None, "BATCH_FAILED"
        if len(calls) == 3:
            stopped.set()
        return {
            "next_cursor": "test-cursor", "more": True,
            "counts": {}, "metrics": {}, "errors": 0,
        }, None

    monkeypatch.setattr(background_workers, "run_child", batch)
    args = Namespace(job="checkout-reminders", poll=True, stats=False, interval=0)
    assert background_workers.supervise(args) == 0
    assert calls == [None, "test-cursor", "test-cursor"]


def test_supervisor_handles_database_failure_without_logging_configuration(worker_env):
    secret = "placeholder-private-dsn"
    env = {**worker_env, "DATABASE_URL": secret}
    result = subprocess.run(
        [*COMMAND, "auth-cleanup", "--once"], env=env, capture_output=True,
        timeout=30, check=False,
    )
    assert result.returncode == 1
    assert b"BATCH_FAILED" in result.stderr
    assert secret.encode() not in result.stdout + result.stderr
