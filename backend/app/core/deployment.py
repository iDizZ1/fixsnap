"""Проверки конфигурации закрытого стенда до приёма запросов."""

import os
import re
from pathlib import Path

from pydantic import ValidationError, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import make_url

from app.core.config import BACKEND_DIR, Settings
from app.integrations.storage.config import StorageSettings
from app.modules.auth.config import AuthSettings
from app.modules.documents.config import DocumentSettings
from app.modules.invitations.config import InvitationSettings
from app.modules.media.config import MediaSettings

_HOST = re.compile(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?"
                   r"(?:\.[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?)+\Z")


class DeploymentSettings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="DEPLOY_", env_file=BACKEND_DIR / ".env",
        env_file_encoding="utf-8", extra="ignore", hide_input_in_errors=True,
    )

    enabled: bool = False
    host: str = "fixsnap.staging.test"
    alembic_config: Path = BACKEND_DIR / "alembic.ini"

    @field_validator("host")
    @classmethod
    def validate_host(cls, value: str) -> str:
        if len(value) > 253 or not _HOST.fullmatch(value):
            raise ValueError("Укажите один DNS-домен стенда без схемы, порта и wildcard")
        return value


def validate_deployment(settings: DeploymentSettings) -> None:
    """Не раскрываем значения настроек и проверяем изоляцию стенда."""
    if not settings.enabled:
        return
    try:
        auth = AuthSettings()
        invitations = InvitationSettings()
        storage = StorageSettings()
        media = MediaSettings()
        DocumentSettings()
        db = make_url(Settings().database_url.get_secret_value())
        keys = (
            auth.jwt_secret, auth.otp_hmac_secret, auth.rate_limit_secret,
            invitations.code_hmac_secret, invitations.rate_limit_secret,
        )
        if len({key.get_secret_value() for key in keys}) != len(keys):
            raise ValueError("Повтор ключа")
        if (auth.env != "production" or not auth.allows_fake_provider()
                or db.database != "fixsnap_staging" or db.username != "fixsnap"
                or len((db.password or "").encode()) < 32 or os.getenv("TEST_DATABASE_URL")):
            raise ValueError("Нарушена изоляция стенда")
        if storage.backend == "local" and (
            not storage.local_root.is_absolute()
            or storage.local_root == Path(storage.local_root.anchor)
        ):
            raise ValueError("Нужен абсолютный приватный каталог")
        if storage.s3_allow_insecure_loopback:
            raise ValueError("Для стенда нужен TLS к S3")
        if storage.image_max_bytes > 10 * 1024 * 1024 or media.receive_timeout_seconds > 60:
            raise ValueError("Лимиты загрузки не согласованы с прокси")
        if not settings.alembic_config.is_absolute() or not settings.alembic_config.is_file():
            raise ValueError("Нет конфигурации миграций")
    except (ValidationError, ValueError, OSError):
        raise RuntimeError("Некорректная конфигурация закрытого стенда") from None
