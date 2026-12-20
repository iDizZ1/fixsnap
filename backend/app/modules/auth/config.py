import re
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
    allow_fake_otp_in_production: bool = False
    otp_provider: Literal["fake", "demo"] | None = None
    demo_enabled: bool = False

    def allows_fake_provider(self) -> bool:
        return self.env in {"development", "test"} or (
            self.env == "production" and self.allow_fake_otp_in_production
        )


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
    otp_provider: Literal["fake", "demo"] = Field()
    demo_owner_phone: SecretStr = SecretStr("")
    demo_tenant_phone: SecretStr = SecretStr("")
    demo_login_codes: SecretStr = SecretStr("")
    demo_signature_codes: SecretStr = SecretStr("")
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
        if self.otp_provider == "fake":
            if self.demo_enabled:
                raise ValueError("DemoOTP требует выбора demo-провайдера")
            if not self.allows_fake_provider():
                raise ValueError("Тестовый провайдер запрещён без явного разрешения окружения")
        else:
            self._validate_demo()
        return self

    def _validate_demo(self) -> None:
        # Локальный import: security использует AuthSettings для JWT.
        from app.modules.auth.security import normalize_phone

        if not self.demo_enabled or self.env not in {"development", "test"}:
            raise ValueError("DemoOTP запрещён без явного разрешения локального окружения")
        try:
            owner = normalize_phone(self.demo_owner_phone.get_secret_value())
            tenant = normalize_phone(self.demo_tenant_phone.get_secret_value())
        except ValueError:
            raise ValueError("DemoOTP требует два корректных тестовых телефона") from None
        if owner == tenant:
            raise ValueError("DemoOTP требует разные тестовые телефоны")
        self.demo_owner_phone = SecretStr(owner)
        self.demo_tenant_phone = SecretStr(tenant)
        login = self.demo_code_pair("login")
        signature = self.demo_code_pair("signature")
        if (
            len(login) != 2 or len(signature) != 2
            or any(re.fullmatch(r"[0-9]{6}", code) is None for code in (*login, *signature))
            or len(set((*login, *signature))) != 4
        ):
            raise ValueError("DemoOTP требует четыре различных шестизначных ASCII-кода")

    def demo_code_pair(self, purpose: Literal["login", "signature"]) -> tuple[str, ...]:
        value = self.demo_login_codes if purpose == "login" else self.demo_signature_codes
        return tuple(value.get_secret_value().split(","))

    def allows_demo_recipient(self, phone: str) -> bool:
        return (
            self.otp_provider == "demo"
            and self.demo_enabled
            and self.env in {"development", "test"}
            and phone in {
                self.demo_owner_phone.get_secret_value(),
                self.demo_tenant_phone.get_secret_value(),
            }
        )


@lru_cache
def get_auth_settings() -> AuthSettings:
    return AuthSettings()
