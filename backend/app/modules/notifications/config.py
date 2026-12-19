from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict

from app.core.config import BACKEND_DIR
from app.modules.auth.config import AuthEnvironment


class NotificationSettings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="NOTIFICATIONS_", env_file=BACKEND_DIR / ".env",
        env_file_encoding="utf-8", extra="ignore", hide_input_in_errors=True,
    )

    stub_enabled: bool = False


@lru_cache
def stub_enabled() -> bool:
    return NotificationSettings().stub_enabled and AuthEnvironment().env in {"development", "test"}
