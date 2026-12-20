import pytest
from alembic.runtime.migration import MigrationContext
from sqlalchemy import text

from app.core.deployment import DeploymentSettings
from app.db.schema import expected_head
from app.scripts import staging_migrate


def test_staging_migration_lock_and_repeat(concurrent_auth_engine, monkeypatch):
    # Фикстура уже изолировала схему в fixsnap_test. Не направляем команду на staging.
    engine = concurrent_auth_engine
    monkeypatch.setattr(staging_migrate, "get_engine", lambda: engine)
    monkeypatch.setattr(staging_migrate, "validate_deployment", lambda _: None)
    settings = DeploymentSettings(enabled=True)
    with engine.connect() as blocker:
        assert blocker.scalar(text("SELECT pg_try_advisory_lock(:key)"),
                              {"key": staging_migrate.MIGRATION_LOCK})
        blocker.commit()
        try:
            with pytest.raises(RuntimeError, match="Другая миграция"):
                staging_migrate.upgrade(settings)
        finally:
            blocker.execute(text("SELECT pg_advisory_unlock(:key)"),
                            {"key": staging_migrate.MIGRATION_LOCK})
            blocker.commit()
    staging_migrate.upgrade(settings)
    staging_migrate.upgrade(settings)
    with engine.connect() as connection:
        assert MigrationContext.configure(connection).get_current_heads() == (
            expected_head(settings.alembic_config),
        )
        assert connection.scalar(text("SELECT pg_try_advisory_lock(:key)"),
                                 {"key": staging_migrate.MIGRATION_LOCK})
        connection.execute(text("SELECT pg_advisory_unlock(:key)"),
                           {"key": staging_migrate.MIGRATION_LOCK})
        connection.commit()


def test_staging_migration_refuses_local_mode():
    with pytest.raises(RuntimeError, match="закрытого стенда"):
        staging_migrate.upgrade(DeploymentSettings(enabled=False))
