from concurrent.futures import ThreadPoolExecutor

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.integrations.otp.base import DeliveryOutcome
from app.integrations.otp.mailbox import TestMailboxProvider
from app.main import create_app
from app.modules.auth.config import AuthSettings
from app.scripts import test_otp

OWNER = "+12025550101"
TENANT = "+12025550102"


@pytest.fixture
def mailbox(tmp_path):
    root = tmp_path / "mailbox"
    root.mkdir(mode=0o700)
    return TestMailboxProvider(root, {"owner": OWNER, "tenant": TENANT})


def test_delivery_is_private_and_one_time(mailbox):
    def send(phone, code):
        return mailbox.send_code(phone, code, ttl_seconds=60, timeout_seconds=1)

    first = send(OWNER, "000001")
    second = send(OWNER, "000002")
    third = send(TENANT, "000003")
    assert all(item.outcome == DeliveryOutcome.ACCEPTED for item in (first, second, third))
    assert len({item.provider_request_id for item in (first, second, third)}) == 3
    assert send("+12025550104", "000004").outcome == DeliveryOutcome.REJECTED
    assert len(list(mailbox.root.glob("*.json"))) == 3
    with ThreadPoolExecutor(2) as executor:
        reads = list(executor.map(mailbox.read_latest, ["owner", "owner"]))
    assert [record.code for record in reads if record] == ["000002"]
    assert mailbox.read_latest("tenant").code == "000003"
    assert not list(mailbox.root.glob("*.json"))


def test_expired_messages_are_removed(mailbox, monkeypatch):
    monkeypatch.setattr("app.integrations.otp.mailbox.time.time_ns", lambda: 0)
    mailbox.send_code(OWNER, "000001", ttl_seconds=1, timeout_seconds=1)
    mailbox.send_code(TENANT, "000002", ttl_seconds=1, timeout_seconds=1)
    monkeypatch.setattr("app.integrations.otp.mailbox.time.time_ns", lambda: 10**9)
    assert mailbox.read_latest("owner") is None
    mailbox.expire()
    assert not list(mailbox.root.glob("*.json"))


@pytest.mark.parametrize("change", [
    {"env": "production"},
    {"env": "disabled"},
    {"test_mailbox_enabled": False},
    {"test_mailbox_aliases": {}},
    {"test_mailbox_aliases": {"owner": "+12025550000"}},
    {"test_mailbox_aliases": {"owner": OWNER, "tenant": OWNER}},
    {"test_mailbox_root": "relative"},
])
def test_auth_settings_gate_mailbox(auth_settings, mailbox, change):
    settings = auth_settings.model_dump() | {
        "otp_provider": "test_mailbox",
        "test_mailbox_aliases": {"owner": OWNER},
        "test_mailbox_enabled": True,
        "test_mailbox_root": mailbox.root,
    }
    assert AuthSettings.model_validate(settings).otp_provider == "test_mailbox"
    with pytest.raises(ValidationError):
        AuthSettings.model_validate(settings | change)


def test_production_api_startup_rejects_mailbox(monkeypatch):
    monkeypatch.setenv("AUTH_ENV", "production")
    monkeypatch.setenv("AUTH_OTP_PROVIDER", "test_mailbox")
    monkeypatch.setenv("AUTH_TEST_MAILBOX_ENABLED", "true")
    for name, char in (("JWT", "j"), ("OTP_HMAC", "o"), ("RATE_LIMIT", "r")):
        monkeypatch.setenv(f"AUTH_{name}_SECRET", char * 32)
    with pytest.raises(RuntimeError, match="Некорректная конфигурация авторизации"):
        with TestClient(create_app()) as client:
            client.get("/api/v1/health")


def test_operator_command_requires_tty(mailbox, monkeypatch, capsys):
    mailbox.send_code(OWNER, "000001", ttl_seconds=60, timeout_seconds=1)
    monkeypatch.setattr("sys.argv", ["test_otp", "read", "--alias", "owner"])
    assert test_otp.main() == 1
    assert "000001" not in capsys.readouterr().out
    assert mailbox.read_latest("owner").code == "000001"
