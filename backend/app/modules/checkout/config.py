from functools import lru_cache

from pydantic import PositiveInt, ValidationError
from pydantic_settings import BaseSettings, SettingsConfigDict

from app.core.config import BACKEND_DIR
from app.core.exceptions import ServiceUnavailableError


class CheckoutSettings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="CHECKOUT_", env_file=BACKEND_DIR / ".env", env_file_encoding="utf-8",
        env_ignore_empty=True, extra="ignore", hide_input_in_errors=True,
    )

    max_tasks: PositiveInt = 2000
    max_sealed_photos_per_task: PositiveInt = 4
    max_evidence_per_side_per_finding: PositiveInt = 5
    max_bytes: PositiveInt = 5368709120
    max_findings_per_task: PositiveInt = 10


@lru_cache
def settings() -> CheckoutSettings:
    try:
        return CheckoutSettings()
    except ValidationError:
        raise ServiceUnavailableError("Выезд не настроен") from None
