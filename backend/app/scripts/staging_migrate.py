"""Применение и проверка единственной ветви миграций."""

from alembic import command
from alembic.config import Config
from alembic.migration import MigrationContext
from alembic.script import ScriptDirectory
from alembic.util.exc import CommandError
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.db.session import get_engine


def migrate() -> None:
    config = Config("alembic.ini")
    scripts = ScriptDirectory.from_config(config)
    heads = scripts.get_heads()
    if len(heads) != 1:
        raise CommandError("Ожидается один head Alembic")

    with get_engine().connect() as connection:
        # Блокировка сохраняется между транзакциями Alembic на этом соединении.
        acquired = connection.scalar(text("SELECT pg_try_advisory_lock(990101)"))
        connection.commit()
        if not acquired:
            raise CommandError("Уже выполняются миграции стенда")
        try:
            config.attributes["connection"] = connection
            command.upgrade(config, "head")
            command.current(config)
            if set(MigrationContext.configure(connection).get_current_heads()) != set(heads):
                raise CommandError("Версия базы не совпадает с head")
            connection.commit()
            command.check(config)
        finally:
            connection.rollback()
            connection.execute(text("SELECT pg_advisory_unlock(990101)"))
            connection.commit()


def main() -> int:
    try:
        migrate()
    except (CommandError, SQLAlchemyError, ValueError):
        print("Миграции стенда не прошли. Проверьте подключение, head и состояние схемы.")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
