from functools import lru_cache
from typing import Literal

from pydantic import Field, FiniteFloat, PositiveInt, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from app.core.config import BACKEND_DIR


class AuthEnvironment(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="AUTH_",
        env_file=BACKEND_DIR / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
        hide_input_in_errors=True,
    )

    env: Literal["disabled", "development", "test", "production"] = "disabled"


class AuthMaintenanceSettings(AuthEnvironment):
    otp_resend_seconds: PositiveInt = 60
    challenge_retention_days: PositiveInt = 7
    session_retention_days: PositiveInt = 30
    rate_limit_retention_days: PositiveInt = 7


class AuthSettings(AuthMaintenanceSettings):
    jwt_secret: SecretStr
    otp_hmac_secret: SecretStr
    rate_limit_secret: SecretStr
    jwt_issuer: str = Field(default="fixsnap", min_length=1)
    jwt_audience: str = Field(default="fixsnap-api", min_length=1)
    jwt_algorithm: Literal["HS256"] = "HS256"
    otp_provider: Literal["fake"]
    otp_timeout_seconds: FiniteFloat = Field(default=5, gt=0)
    otp_ttl_seconds: PositiveInt = 300
    otp_max_attempts: PositiveInt = 5
    send_phone_limit: PositiveInt = 5
    send_ip_limit: PositiveInt = 20
    send_window_seconds: PositiveInt = 3600
    verify_phone_limit: PositiveInt = 10
    verify_ip_limit: PositiveInt = 60
    verify_window_seconds: PositiveInt = 900
    access_ttl_seconds: PositiveInt = 900
    session_ttl_seconds: PositiveInt = 2592000

    @model_validator(mode="after")
    def validate_auth_settings(self) -> "AuthSettings":
        keys = [
            self.jwt_secret.get_secret_value().encode(),
            self.otp_hmac_secret.get_secret_value().encode(),
            self.rate_limit_secret.get_secret_value().encode(),
        ]
        if any(len(key) < 32 for key in keys) or len(set(keys)) != len(keys):
            raise ValueError("Для авторизации нужны три разных секретных ключа от 32 байт")
        if self.env not in {"development", "test"}:
            raise ValueError("Тестовый провайдер доступен только в development и test")
        return self


@lru_cache
def get_auth_settings() -> AuthSettings:
    return AuthSettings()
