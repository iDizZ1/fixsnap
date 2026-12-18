import pytest
from alembic.util.exc import CommandError
from sqlalchemy import text

from app.scripts import staging_migrate


def test_staging_migrate_is_repeatable_and_rejects_schema_drift(
    concurrent_auth_engine, monkeypatch,
):
    monkeypatch.setattr(staging_migrate, "get_engine", lambda: concurrent_auth_engine)
    staging_migrate.migrate()
    staging_migrate.migrate()

    with concurrent_auth_engine.begin() as connection:
        connection.execute(text("CREATE TABLE staging_test_drift (id integer)"))
    with pytest.raises(CommandError, match="upgrade operations"):
        staging_migrate.migrate()

    with concurrent_auth_engine.begin() as connection:
        connection.execute(text("DROP TABLE staging_test_drift"))
    # Даже после ошибки проверки соединение и блокировка освобождаются.
    staging_migrate.migrate()
