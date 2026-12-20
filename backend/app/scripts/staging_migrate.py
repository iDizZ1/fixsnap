"""Однократное обновление схемы стенда с межпроцессной блокировкой."""

import logging

from alembic.runtime.migration import MigrationContext
from sqlalchemy import text

from alembic import command
from app.core.deployment import DeploymentSettings, validate_deployment
from app.db.schema import expected_head, migration_config
from app.db.session import get_engine

# Постоянный ключ только для миграций FixSnap в пределах БД.
MIGRATION_LOCK = 703194001


def upgrade(settings: DeploymentSettings) -> None:
    if not settings.enabled:
        raise RuntimeError("Команда предназначена только для закрытого стенда")
    validate_deployment(settings)
    config = migration_config(settings.alembic_config)
    head = expected_head(settings.alembic_config)
    with get_engine().connect() as connection:
        if not connection.scalar(text("SELECT pg_try_advisory_lock(:key)"),
                                 {"key": MIGRATION_LOCK}):
            raise RuntimeError("Другая миграция уже выполняется")
        connection.commit()
        try:
            connection.execute(text("SET lock_timeout = '10s'"))
            connection.execute(text("SET statement_timeout = '300s'"))
            connection.commit()
            config.attributes["connection"] = connection
            command.upgrade(config, "head")
            if MigrationContext.configure(connection).get_current_heads() != (head,):
                raise RuntimeError("Версия схемы не соответствует сборке")
            connection.commit()
        finally:
            connection.rollback()
            connection.execute(text("SELECT pg_advisory_unlock(:key)"), {"key": MIGRATION_LOCK})
            connection.commit()


def main() -> int:
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    try:
        upgrade(DeploymentSettings())
    except Exception as error:
        logging.error("Миграция стенда остановлена: %s", type(error).__name__)
        return 1
    logging.info("Схема стенда соответствует сборке")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
