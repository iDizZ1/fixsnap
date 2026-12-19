from functools import lru_cache

from pydantic import HttpUrl, PositiveInt, SecretStr, ValidationError, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from app.core.config import BACKEND_DIR
from app.core.exceptions import ServiceUnavailableError


class InvitationMaintenanceSettings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="INVITATION_",
        env_file=BACKEND_DIR / ".env",
        env_file_encoding="utf-8",
        env_ignore_empty=True,
        extra="ignore",
        hide_input_in_errors=True,
    )

    rate_limit_retention_days: PositiveInt = 7


class InvitationSettings(InvitationMaintenanceSettings):
    code_hmac_secret: SecretStr
    rate_limit_secret: SecretStr
    ttl_seconds: PositiveInt = 259200
    issue_user_limit: PositiveInt = 10
    issue_contract_limit: PositiveInt = 5
    issue_window_seconds: PositiveInt = 3600
    redeem_user_limit: PositiveInt = 5
    redeem_phone_limit: PositiveInt = 5
    redeem_ip_limit: PositiveInt = 30
    redeem_window_seconds: PositiveInt = 900
    link_base_url: HttpUrl | None = None

    @model_validator(mode="after")
    def validate_invitation_settings(self) -> "InvitationSettings":
        keys = (
            self.code_hmac_secret.get_secret_value().encode(),
            self.rate_limit_secret.get_secret_value().encode(),
        )
        if any(len(key) < 32 for key in keys) or keys[0] == keys[1]:
            raise ValueError("Для приглашений нужны два разных ключа от 32 байт")
        url = self.link_base_url
        if url is not None and (
            url.scheme != "https"
            or url.username is not None
            or url.password is not None
            or url.query is not None
            or url.fragment is not None
        ):
            raise ValueError("Укажите HTTPS-адрес без параметров, учётных данных и фрагмента")
        return self


@lru_cache
def get_invitation_settings() -> InvitationSettings:
    try:
        return InvitationSettings()
    except ValidationError:
        raise ServiceUnavailableError() from None
