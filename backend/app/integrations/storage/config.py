from functools import lru_cache
from ipaddress import ip_address
from pathlib import Path
from typing import Literal

from pydantic import FiniteFloat, HttpUrl, PositiveInt, ValidationError, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from app.core.config import BACKEND_DIR
from app.integrations.storage.exceptions import StorageUnavailableError


def _is_loopback(host: str) -> bool:
    if host == "localhost":
        return True
    try:
        return ip_address(host.strip("[]")).is_loopback
    except ValueError:
        return False


class StorageSettings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="STORAGE_",
        env_file=BACKEND_DIR / ".env",
        env_file_encoding="utf-8",
        env_ignore_empty=True,
        extra="ignore",
        hide_input_in_errors=True,
    )

    backend: Literal["local", "s3"] = "local"
    local_root: Path | None = None
    s3_bucket: str | None = None
    s3_region: str | None = None
    s3_endpoint_url: HttpUrl | None = None
    s3_allow_insecure_loopback: bool = False
    s3_addressing_style: Literal["auto", "path", "virtual"] = "auto"
    s3_connect_timeout_seconds: FiniteFloat = 5
    s3_read_timeout_seconds: FiniteFloat = 30
    image_max_bytes: PositiveInt = 10 * 1024 * 1024
    image_max_width: PositiveInt = 8192
    image_max_height: PositiveInt = 8192
    image_max_pixels: PositiveInt = 25_000_000

    @model_validator(mode="after")
    def validate_provider_settings(self) -> "StorageSettings":
        if self.backend == "local" and self.local_root is None:
            raise ValueError("Укажите корневой каталог хранилища")
        if self.backend == "s3" and (not self.s3_bucket or not self.s3_bucket.strip()):
            raise ValueError("Укажите bucket хранилища")
        if min(self.s3_connect_timeout_seconds, self.s3_read_timeout_seconds) <= 0:
            raise ValueError("Таймауты хранилища должны быть положительными")
        url = self.s3_endpoint_url
        if url is not None:
            if url.username or url.password or url.query is not None or url.fragment is not None:
                raise ValueError("Адрес хранилища должен быть без учётных данных и параметров")
            if url.scheme != "https" and not (
                self.s3_allow_insecure_loopback and _is_loopback(url.host or "")
            ):
                raise ValueError("Для S3 требуется HTTPS")
        return self


@lru_cache
def get_storage_settings() -> StorageSettings:
    try:
        return StorageSettings()
    except ValidationError:
        raise StorageUnavailableError("Хранилище не настроено") from None
