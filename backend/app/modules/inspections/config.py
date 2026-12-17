from functools import lru_cache

from pydantic import PositiveInt, ValidationError
from pydantic_settings import BaseSettings, SettingsConfigDict

from app.core.config import BACKEND_DIR
from app.core.exceptions import ServiceUnavailableError


class InspectionSettings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="INSPECTIONS_", env_file=BACKEND_DIR / ".env", env_file_encoding="utf-8",
        env_ignore_empty=True, extra="ignore", hide_input_in_errors=True,
    )

    default_due_days: PositiveInt = 7
    max_rooms: PositiveInt = 100
    max_tasks: PositiveInt = 500
    max_sealed_photos_per_task: PositiveInt = 4
    max_bytes: PositiveInt = 2147483648
    contract_max_bytes: PositiveInt = 5368709120
    max_findings_per_task: PositiveInt = 10


@lru_cache
def settings() -> InspectionSettings:
    try:
        return InspectionSettings()
    except ValidationError:
        raise ServiceUnavailableError("Осмотры не настроены") from None
