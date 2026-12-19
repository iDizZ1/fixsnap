from datetime import UTC, datetime, timedelta
from uuid import uuid4

import jwt
import pytest
from pydantic import ValidationError

from app.modules.auth.config import AuthSettings
from app.modules.auth.enums import ChallengePurpose, DeliveryChannel
from app.modules.auth.security import (
    create_access_token,
    decode_access_token,
    generate_otp,
    generate_refresh_token,
    hash_refresh_token,
    make_code_hmac,
    normalize_phone,
    refresh_session_id,
)


def test_phone_normalization() -> None:
    assert normalize_phone(" +1 (202) 555-0100 ") == "+12025550100"
    for number in ("2025550100", "+999", "+1 202 555 0100 ext.3", "+" + "1" * 64):
        with pytest.raises(ValueError):
            normalize_phone(number)


def test_otp_keeps_leading_zero_and_binds_context(monkeypatch) -> None:
    monkeypatch.setattr("app.modules.auth.security.secrets.randbelow", lambda _: 123)
    code = generate_otp()
    assert code == "000123"
    first = (b"x" * 32, uuid4(), "+12025550100", ChallengePurpose.LOGIN)
    sms = make_code_hmac(*first, DeliveryChannel.SMS, code)
    assert len(sms) == 32
    assert sms == make_code_hmac(*first, DeliveryChannel.SMS, code)
    assert sms != make_code_hmac(*first, DeliveryChannel.TELEGRAM, code)
    assert sms != make_code_hmac(*first, DeliveryChannel.SMS, "000124")


def test_refresh_token_shape_and_hash() -> None:
    session_id = uuid4()
    token = generate_refresh_token(session_id)
    assert refresh_session_id(token) == session_id
    assert len(hash_refresh_token(token)) == 32
    assert hash_refresh_token(token) != hash_refresh_token(generate_refresh_token(session_id))
    with pytest.raises(ValueError):
        refresh_session_id(f"{session_id}.short")


def test_access_token_bound_by_session(auth_settings: AuthSettings) -> None:
    user_id, session_id = uuid4(), uuid4()
    now = datetime.now(UTC)
    token, expires_in = create_access_token(
        auth_settings, user_id, session_id, now + timedelta(seconds=30), now,
    )
    assert expires_in == 30
    claims = decode_access_token(auth_settings, token)
    assert (claims.user_id, claims.session_id) == (user_id, session_id)


@pytest.mark.parametrize(
    "change",
    [
        {"iss": "other"},
        {"aud": "other"},
        {"token_type": "refresh"},
        {"exp": 1},
        {"sid": "wrong"},
    ],
)
def test_rejects_invalid_jwt_claims(auth_settings: AuthSettings, change: dict) -> None:
    now = datetime.now(UTC)
    token, _ = create_access_token(
        auth_settings, uuid4(), uuid4(), now + timedelta(minutes=3), now,
    )
    claims = jwt.decode(token, options={"verify_signature": False})
    claims.update(change)
    invalid = jwt.encode(claims, auth_settings.jwt_secret.get_secret_value(), algorithm="HS256")
    with pytest.raises(jwt.InvalidTokenError):
        decode_access_token(auth_settings, invalid)


def test_rejects_bad_jwt_signature(auth_settings: AuthSettings) -> None:
    now = datetime.now(UTC)
    token, _ = create_access_token(
        auth_settings, uuid4(), uuid4(), now + timedelta(minutes=3), now,
    )
    claims = jwt.decode(token, options={"verify_signature": False})
    other = jwt.encode(claims, "x" * 32, algorithm="HS256")
    with pytest.raises(jwt.InvalidTokenError):
        decode_access_token(auth_settings, other)


def test_rejects_missing_secrets_and_fake_in_production(auth_settings: AuthSettings) -> None:
    with pytest.raises(ValidationError):
        AuthSettings(env="test", otp_provider="fake", jwt_secret="")
    with pytest.raises(ValidationError, match="Тестовый провайдер"):
        AuthSettings.model_validate(auth_settings.model_dump() | {"env": "production"})


def test_fake_in_production_requires_explicit_opt_in(auth_settings: AuthSettings) -> None:
    values = auth_settings.model_dump() | {
        "env": "production", "allow_fake_otp_in_production": True,
    }
    assert AuthSettings.model_validate(values).allows_fake_provider()
    with pytest.raises(ValidationError, match="Тестовый провайдер"):
        AuthSettings.model_validate(values | {"env": "disabled"})
