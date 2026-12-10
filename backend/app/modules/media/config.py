from functools import lru_cache

from pydantic import PositiveInt, ValidationError
from pydantic_settings import BaseSettings, SettingsConfigDict

from app.core.config import BACKEND_DIR
from app.core.exceptions import ServiceUnavailableError

MULTIPART_OVERHEAD = 64 * 1024
MAX_TEXT_PART_BYTES = 1024
CACHE_CONTROL = "private, no-store"
KEY_PREFIX = "images/media/"
EXTENSIONS = {"image/jpeg": "jpg", "image/png": "png", "image/webp": "webp"}


class MediaSettings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="MEDIA_",
        env_file=BACKEND_DIR / ".env",
        env_file_encoding="utf-8",
        env_ignore_empty=True,
        extra="ignore",
        hide_input_in_errors=True,
    )

    room_max_photos: PositiveInt = 20
    item_max_photos: PositiveInt = 10
    contract_max_bytes: PositiveInt = 500 * 1024 * 1024
    review_evidence_max_bytes: PositiveInt = 100 * 1024 * 1024
    user_max_pending: PositiveInt = 3
    contract_max_unsettled_bytes: PositiveInt = 100 * 1024 * 1024
    max_concurrent_uploads: PositiveInt = 4
    receive_timeout_seconds: PositiveInt = 60
    upload_lease_seconds: PositiveInt = 180
    cleanup_lease_seconds: PositiveInt = 180


@lru_cache
def get_media_settings() -> MediaSettings:
    try:
        return MediaSettings()
    except ValidationError:
        raise ServiceUnavailableError("Модуль фотографий не настроен") from None
