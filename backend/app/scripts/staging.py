"""Проверка и запуск процессов закрытого стенда."""

import argparse
import os
import re
import sys
from ipaddress import IPv4Address
from tempfile import TemporaryFile

from pydantic import ValidationError
from sqlalchemy.engine import make_url

from app.core.config import Settings
from app.integrations.storage.config import StorageSettings
from app.modules.auth.config import AuthSettings
from app.modules.documents.config import DocumentSettings
from app.modules.invitations.config import InvitationSettings
from app.scripts import staging_migrate

_SECRET = re.compile(r"[0-9a-f]{64}")


def validate() -> StorageSettings:
    settings = Settings()
    auth = AuthSettings()
    if auth.otp_provider != "test_mailbox" or str(auth.test_mailbox_root) != "/run/fixsnap-otp":
        raise ValueError("Стенду требуется тестовая доставка в выделенном tmpfs")
    invitations = InvitationSettings()
    storage = StorageSettings()
    DocumentSettings()

    password = os.environ.get("POSTGRES_PASSWORD", "")
    secrets = (
        password,
        auth.jwt_secret.get_secret_value(),
        auth.otp_hmac_secret.get_secret_value(),
        auth.rate_limit_secret.get_secret_value(),
        invitations.code_hmac_secret.get_secret_value(),
        invitations.rate_limit_secret.get_secret_value(),
    )
    if len(set(secrets)) != len(secrets) or any(
        not _SECRET.fullmatch(key) or len(set(key)) < 8 or key[:32] == key[32:]
        for key in secrets
    ):
        raise ValueError("Задайте шесть разных случайных значений по 32 байта в hex")
    database = make_url(settings.database_url.get_secret_value())
    if (
        database.host != "db" or database.port != 5432 or database.query
        or database.database != os.environ.get("POSTGRES_DB")
        or database.database in {None, "", "fixsnap", "fixsnap_test", "postgres"}
        or database.username != os.environ.get("POSTGRES_USER")
        or not database.username
        or database.password != password
    ):
        raise ValueError("Проверьте адрес и учётные данные PostgreSQL стенда")
    if not re.fullmatch(r"[0-9a-f]{40}", os.environ.get("STAGING_IMAGE_SHA", "")):
        raise ValueError("Требуется полный SHA коммита")
    if storage.backend != "local" or storage.local_root is None:
        raise ValueError("Стенду требуется локальное хранилище")
    if not storage.local_root.is_absolute():
        raise ValueError("Требуется абсолютный путь хранилища")
    IPv4Address(os.environ["STAGING_PROXY_IP"])
    return storage


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("role", choices=("migrate", "api", "documents"))
    args = parser.parse_args()
    try:
        storage = validate()
    except (ValidationError, KeyError, ValueError):
        print("Некорректная конфигурация стенда. Сверьте её с .env.staging.example.")
        return 1

    if args.role == "migrate":
        return staging_migrate.main()
    try:
        with TemporaryFile(dir=storage.local_root), TemporaryFile():
            pass
    except OSError:
        print("Том файлов или временный каталог недоступен для записи.")
        return 1

    if args.role == "api":
        command = [
            "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000",
            "--proxy-headers", "--forwarded-allow-ips", os.environ["STAGING_PROXY_IP"],
            "--no-access-log",
        ]
    else:
        command = ["app.scripts.document_worker", "--poll"]
    os.execv(sys.executable, [sys.executable, "-m", *command])


if __name__ == "__main__":
    raise SystemExit(main())
