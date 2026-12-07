from functools import lru_cache

from botocore.client import BaseClient

from app.integrations.storage.base import StorageProvider
from app.integrations.storage.config import StorageSettings, get_storage_settings
from app.integrations.storage.local import LocalStorageProvider


def build_storage_provider(
    settings: StorageSettings, *, s3_client: BaseClient | None = None,
) -> StorageProvider:
    if settings.backend == "local":
        assert settings.local_root is not None
        return LocalStorageProvider(settings.local_root)

    from app.integrations.storage.s3 import S3StorageProvider

    if s3_client is None:
        import boto3
        from botocore.config import Config
        from botocore.exceptions import BotoCoreError

        from app.integrations.storage.exceptions import StorageUnavailableError

        try:
            s3_client = boto3.client(
                "s3",
                region_name=settings.s3_region,
                endpoint_url=str(settings.s3_endpoint_url) if settings.s3_endpoint_url else None,
                config=Config(
                    connect_timeout=settings.s3_connect_timeout_seconds,
                    read_timeout=settings.s3_read_timeout_seconds,
                    # Повтор после потерянного ответа может скрыть успешную запись.
                    retries={"total_max_attempts": 1, "mode": "standard"},
                    s3={"addressing_style": settings.s3_addressing_style},
                ),
            )
        except BotoCoreError:
            raise StorageUnavailableError("Клиент хранилища S3 недоступен") from None
    assert settings.s3_bucket is not None
    return S3StorageProvider(settings.s3_bucket, s3_client)


@lru_cache
def get_storage_provider() -> StorageProvider:
    return build_storage_provider(get_storage_settings())
