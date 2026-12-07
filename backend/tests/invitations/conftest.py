import pytest
from sqlalchemy.orm import Session

from app.modules.invitations import service
from app.modules.invitations.config import InvitationSettings
from tests.invitations.helpers import WINDOW_START, seed


@pytest.fixture
def invitation_settings() -> InvitationSettings:
    return InvitationSettings(
        code_hmac_secret="c" * 32,
        rate_limit_secret="r" * 32,
        link_base_url="https://example.invalid/invite",
    )


@pytest.fixture
def scenario(concurrent_auth_engine, fixed_invitation_clock):
    with Session(concurrent_auth_engine, expire_on_commit=False) as db:
        records = seed(db)
        db.commit()
        yield db, *records


@pytest.fixture
def fixed_invitation_clock(monkeypatch):
    class FixedClock:
        @staticmethod
        def now(tz):
            return WINDOW_START

    monkeypatch.setattr(service, "datetime", FixedClock)


@pytest.fixture
def fixed_invitation_secrets(monkeypatch):
    tokens = iter([
        "invitation_log_probe_initial".ljust(43, "x"),
        "invitation_log_probe_resend".ljust(43, "x"),
    ])
    codes = iter(["024681", "135790"])
    monkeypatch.setattr(service, "generate_token", lambda: next(tokens))
    monkeypatch.setattr(service, "generate_code", lambda: next(codes))
