"""Тесты не должны читать локальный backend/.env."""

from pathlib import Path

from app.modules.auth.config import AuthSettings


def test_explicit_settings_ignore_env_file(tmp_path: Path):
    env_file = tmp_path / ".env"
    env_file.write_text(
        "AUTH_ENV=production\nAUTH_OTP_PROVIDER=demo\nAUTH_DEMO_ENABLED=true\n",
        encoding="utf-8",
    )
    settings = AuthSettings(
        _env_file=None,
        env="test",
        otp_provider="fake",
        jwt_secret="j" * 32,
        otp_hmac_secret="o" * 32,
        rate_limit_secret="r" * 32,
    )
    assert settings.env == "test"
    assert settings.otp_provider == "fake"
