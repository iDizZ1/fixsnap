from urllib.parse import urlsplit

import pytest
from pydantic import ValidationError

from app.modules.invitations import security
from app.modules.invitations.config import InvitationSettings
from app.modules.invitations.schemas import InvitationCredentials


@pytest.fixture(name="invitation_settings")
def invitation_settings() -> InvitationSettings:
    return InvitationSettings(
        code_hmac_secret="c" * 32,
        rate_limit_secret="r" * 32,
        link_base_url="https://example.invalid/invite",
    )


def test_secrets(invitation_settings, monkeypatch):
    monkeypatch.setattr(security.secrets, "randbelow", lambda _: 42)
    assert security.generate_code() == "000042"
    token = security.generate_token()
    assert len(token) == 43
    assert token != security.generate_token()
    assert len(security.hash_token(token)) == 32
    assert security.make_code_hmac(
        invitation_settings, "+12025550102", "000042",
    ) != security.make_code_hmac(invitation_settings, "+12025550103", "000042")
    url = urlsplit(security.build_invite_url(invitation_settings, token))
    assert url.query == ""
    assert url.fragment == f"token={token}"


@pytest.mark.parametrize("body", [
    {}, {"code": 123456}, {"code": "１２３４５６"}, {"code": "1234567"},
    {"token": "short"}, {"code": "000042", "token": None}, {"code": "000042", "user_id": "extra"},
])
def test_bad_credentials(body):
    with pytest.raises(ValidationError):
        InvitationCredentials.model_validate(body)


def test_keys_and_https_are_required():
    with pytest.raises(ValidationError):
        InvitationSettings(code_hmac_secret="x" * 32, rate_limit_secret="x" * 32)
    with pytest.raises(ValidationError):
        InvitationSettings(
            code_hmac_secret="c" * 32, rate_limit_secret="r" * 32,
            link_base_url="http://example.invalid/invite",
        )
