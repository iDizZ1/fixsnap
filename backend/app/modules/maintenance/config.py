from functools import lru_cache

from pydantic import PositiveInt, ValidationError
from pydantic_settings import BaseSettings, SettingsConfigDict

from app.core.config import BACKEND_DIR
from app.core.exceptions import ServiceUnavailableError


class MaintenanceSettings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="MAINTENANCE_", env_file=BACKEND_DIR / ".env", env_file_encoding="utf-8",
        env_ignore_empty=True, extra="ignore", hide_input_in_errors=True,
    )

    before_max_photos: PositiveInt = 5
    after_max_photos: PositiveInt = 5
    contract_max_bytes: PositiveInt = 500 * 1024 * 1024
    max_drafts: PositiveInt = 5
    max_requests: PositiveInt = 200
    max_comment_length: PositiveInt = 2000


@lru_cache
def get_maintenance_settings() -> MaintenanceSettings:
    try:
        return MaintenanceSettings()
    except ValidationError:
        raise ServiceUnavailableError("Модуль заявок не настроен") from None
