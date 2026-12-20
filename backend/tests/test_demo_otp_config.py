import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.integrations.otp.base import DeliveryOutcome
from app.integrations.otp.demo import DemoOtpProvider
from app.integrations.otp.fake import FakeOtpProvider
from app.main import create_app
from app.modules.auth.config import AuthSettings, get_auth_settings
from app.modules.auth.errors import AuthError
from app.modules.auth.otp_codes import select_demo_code, select_otp_code, validate_demo_recipient
from app.modules.auth.router import get_otp_provider


@pytest.mark.parametrize("env", ["development", "test"])
def test_demo_config_normalizes_and_preserves_leading_zero(demo_settings, env):
    settings = AuthSettings(**(demo_settings.model_dump() | {"env": env}), _env_file=None)
    assert settings.allows_demo_recipient("+12025550101")
    assert settings.allows_demo_recipient("+12025550102")
    assert settings.demo_code_pair("login")[0].startswith("0")
    assert settings.demo_code_pair("signature")[0].startswith("0")
    assert settings.demo_enabled
    assert settings.otp_provider == "demo"


@pytest.mark.parametrize("change", [
    {"env": "production"},
    {"env": "production", "allow_fake_otp_in_production": True},
    {"env": "disabled", "allow_fake_otp_in_production": True},
    {"demo_enabled": False},
    {"otp_provider": "fake"},
    {"otp_provider": "unknown"},
    {"demo_owner_phone": ""},
    {"demo_tenant_phone": "+999"},
    {"demo_tenant_phone": "+1 (202) 555-0101"},
    {"demo_login_codes": ""},
    {"demo_login_codes": "012301"},
    {"demo_login_codes": "012301,012301"},
    {"demo_login_codes": "012301,023401"},
    {"demo_login_codes": "12345,012302"},
    {"demo_signature_codes": "１２３４５６,023402"},
    {"demo_signature_codes": "023401, 23402"},
    {"demo_signature_codes": ""},
])
def test_bad_demo_settings_fail_closed(demo_settings, change):
    with pytest.raises(ValidationError) as error:
        AuthSettings(**(demo_settings.model_dump() | change), _env_file=None)
    for field in (
        "demo_owner_phone", "demo_tenant_phone", "demo_login_codes",
        "demo_signature_codes", "jwt_secret", "otp_hmac_secret", "rate_limit_secret",
    ):
        value = getattr(demo_settings, field).get_secret_value()
        assert bool(value not in str(error.value))
        assert bool(value not in repr(error.value))


@pytest.fixture
def demo_env(monkeypatch, demo_settings):
    for key, value in demo_settings.model_dump().items():
        if hasattr(value, "get_secret_value"):
            value = value.get_secret_value()
        monkeypatch.setenv(f"AUTH_{key.upper()}", str(value))
    get_auth_settings.cache_clear()
    yield
    get_auth_settings.cache_clear()


@pytest.mark.parametrize(("key", "value"), [
    ("AUTH_ENV", "production"),
    ("AUTH_ENV", "disabled"),
    ("AUTH_DEMO_ENABLED", "false"),
    ("AUTH_OTP_PROVIDER", "fake"),
    ("AUTH_OTP_PROVIDER", "unknown"),
    ("AUTH_DEMO_SIGNATURE_CODES", ""),
    ("AUTH_DEMO_OWNER_PHONE", ""),
    ("AUTH_OTP_HMAC_SECRET", ""),
])
def test_invalid_demo_stops_lifespan(demo_env, monkeypatch, key, value):
    monkeypatch.setenv("AUTH_ALLOW_FAKE_OTP_IN_PRODUCTION", "true")
    monkeypatch.setenv(key, value)
    with pytest.raises(RuntimeError, match="Некорректная конфигурация авторизации"):
        with TestClient(create_app()):
            pytest.fail("Ошибка конфигурации не остановила запуск", pytrace=False)


def test_valid_demo_starts_lifespan(demo_env):
    with TestClient(create_app()) as client:
        assert client.get("/api/v1/health").status_code == 200
        assert isinstance(get_otp_provider(get_auth_settings()), DemoOtpProvider)


def test_factory_and_local_delivery(demo_settings, auth_settings, caplog):
    provider = get_otp_provider(demo_settings)
    assert isinstance(provider, DemoOtpProvider)
    assert isinstance(get_otp_provider(auth_settings), FakeOtpProvider)
    code = demo_settings.demo_code_pair("login")[0]
    phone = demo_settings.demo_owner_phone.get_secret_value()
    options = {"ttl_seconds": 300, "timeout_seconds": 5}
    assert provider.send_code(phone, code, **options).outcome == DeliveryOutcome.ACCEPTED
    assert provider.send_code("+12025550103", code, **options).outcome == DeliveryOutcome.REJECTED
    assert provider.send_code(phone, "not-a-code", **options).outcome == DeliveryOutcome.REJECTED
    with pytest.raises(AuthError, match="VALIDATION_ERROR"):
        validate_demo_recipient(demo_settings, "+12025550103")
    validate_demo_recipient(auth_settings, "+12025550103")
    for value in (code, phone, demo_settings.jwt_secret.get_secret_value()):
        assert bool(value not in repr(demo_settings))
        assert bool(value not in repr(provider))
        assert bool(value not in caplog.text)
    with pytest.raises(AuthError, match="SERVICE_UNAVAILABLE"):
        get_otp_provider(auth_settings.model_copy(update={"otp_provider": "unknown"}))


@pytest.mark.parametrize("purpose", ["login", "signature"])
def test_demo_selects_pair_without_random(demo_settings, purpose):
    first, second = demo_settings.demo_code_pair(purpose)

    def unexpected_random():
        pytest.fail("DemoOTP вызвал случайный генератор", pytrace=False)

    assert bool(select_otp_code(
        demo_settings, purpose, unexpected_random, lambda _: False,
    ) == first)
    assert bool(select_otp_code(
        demo_settings, purpose, unexpected_random, lambda code: code == first,
    ) == second)
    assert bool(select_otp_code(
        demo_settings, purpose, unexpected_random, lambda code: code == second,
    ) == first)


def test_unusable_demo_candidates_fail_in_bounded_number_of_steps():
    calls = []

    def collision(value):
        calls.append(value)
        return True

    with pytest.raises(AuthError, match="SERVICE_UNAVAILABLE"):
        select_demo_code(("000001", "000002"), collision)
    assert len(calls) == 2
    with pytest.raises(AuthError, match="SERVICE_UNAVAILABLE"):
        select_demo_code(("000001", "000001"), collision)
    assert len(calls) == 2


def test_fake_still_requires_production_opt_in(auth_settings):
    settings = AuthSettings(
        **(auth_settings.model_dump() | {
            "env": "production", "allow_fake_otp_in_production": True,
        }),
        _env_file=None,
    )
    assert isinstance(get_otp_provider(settings), FakeOtpProvider)
