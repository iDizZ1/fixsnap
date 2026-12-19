from io import StringIO

from alembic.config import Config
from sqlalchemy.dialects import postgresql
from sqlalchemy.orm import configure_mappers
from sqlalchemy.schema import CreateIndex, CreateTable

from alembic import command
from app.core.config import BACKEND_DIR, get_settings
from app.db import models  # noqa: F401 - регистрация моделей
from app.db.base import Base
from app.modules.contracts.enums import ContractRole
from app.modules.inventory.enums import ItemCondition

EXPECTED_TABLES = {
    "act_documents", "document_storage_attempts",
    "notification_events", "user_notifications", "notification_deliveries",
    "checkouts", "checkout_tasks", "checkout_events", "checkout_photos", "checkout_findings",
    "inspections", "inspection_rooms", "inspection_tasks",
    "inspection_events", "inspection_photos", "inspection_findings",
    "users", "properties", "contracts", "contract_participants",
    "inventories", "inventory_rooms", "inventory_items",
    "auth_challenges", "auth_sessions", "auth_rate_limits",
    "contract_invitations", "invitation_rate_limits",
    "media_files", "media_uploads",
    "maintenance_requests", "maintenance_events", "maintenance_photos", "item_observations",
    "inventory_reviews", "item_reviews", "review_evidence_files",
    "acts", "act_revisions", "act_signature_challenges", "act_signatures",
}


def test_domain_tables_and_relationships() -> None:
    configure_mappers()
    assert set(Base.metadata.tables) == EXPECTED_TABLES
    assert "role" not in Base.metadata.tables["users"].columns
    assert Base.metadata.tables["inventory_items"].columns.condition.nullable
    for table in Base.metadata.tables.values():
        assert list(table.primary_key.columns.keys()) == ["id"]
        for fk in table.foreign_keys:
            assert fk.ondelete == "RESTRICT"


def test_inventory_room_composite_key() -> None:
    table = Base.metadata.tables["inventory_items"]
    assert any(
        tuple(fk.column_keys) == ("room_id", "inventory_id")
        and [element.target_fullname for element in fk.elements]
        == ["inventory_rooms.id", "inventory_rooms.inventory_id"]
        for fk in table.foreign_key_constraints
    )


def test_enum_values() -> None:
    assert set(Base.metadata.tables["contract_participants"].c.role.type.enums) == {
        member.value for member in ContractRole
    }
    assert set(Base.metadata.tables["inventory_items"].c.condition.type.enums) == {
        member.value for member in ItemCondition
    }


def test_initial_migration_matches_metadata(monkeypatch) -> None:
    """Сверяем SQL миграции с моделями без подключения к PostgreSQL."""
    monkeypatch.setenv(
        "DATABASE_URL", "postgresql+psycopg://test:placeholder@localhost/fixsnap",
    )
    get_settings.cache_clear()
    output = StringIO()
    config = Config(str(BACKEND_DIR / "alembic.ini"), output_buffer=output)
    try:
        command.upgrade(config, "head", sql=True)
        sql = output.getvalue()
        dialect = postgresql.dialect()
        for table in Base.metadata.sorted_tables:
            start = f"CREATE TABLE {table.name} ("
            actual = sql.split(start, 1)[1].split("\n);", 1)[0]
            expected = str(CreateTable(table).compile(dialect=dialect))
            expected = expected.split(start, 1)[1].rsplit(")", 1)[0]
            # Порядок ограничений в DDL не меняет схему.
            if table.name not in {
                "media_files", "media_uploads", "item_observations", "acts", "act_revisions",
            }:
                assert sorted(_ddl_lines(actual)) == sorted(_ddl_lines(expected)), table.name
            # Таблицы 4.2 меняются через ALTER; их полный DDL проверяется на PostgreSQL.
            for index in table.indexes:
                expected_index = str(CreateIndex(index).compile(dialect=dialect))
                assert expected_index in sql
        output.seek(0)
        output.truncate(0)
        command.downgrade(config, "head:base", sql=True)
        for table in EXPECTED_TABLES:
            assert f"DROP TABLE {table};" in output.getvalue()
    finally:
        get_settings.cache_clear()


def _ddl_lines(ddl: str) -> list[str]:
    return [line.strip().rstrip(",") for line in ddl.splitlines() if line.strip()]
