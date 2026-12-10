"""Переход 0003 ↔ 0004 на исторических таблицах в отдельной схеме."""

from datetime import UTC, datetime, timedelta
from uuid import uuid4

from alembic.config import Config
from sqlalchemy import MetaData, Table, inspect, select
from sqlalchemy.schema import CreateSchema

from alembic import command
from app.core.config import BACKEND_DIR

OLD = "0003_invitations"
NEW = "0004_media"


def _historical_data(connection):
    historical = MetaData()
    now = datetime.now(UTC)
    ids = {}

    def seed(table_name, **values):
        table = Table(table_name, historical, autoload_with=connection)
        ids[table_name] = row_id = uuid4()
        connection.execute(table.insert().values(id=row_id, **values))
        return row_id

    user = seed("users", phone_e164="+79990000901", phone_verified_at=now)
    property_id = seed(
        "properties", manager_user_id=user, city="Москва", address_line="Тестовая",
        timezone="Europe/Moscow",
    )
    contract = seed("contracts", property_id=property_id, created_by_user_id=user)
    seed("contract_participants", contract_id=contract, user_id=user, role="OWNER")
    inventory = seed("inventories", contract_id=contract)
    room = seed("inventory_rooms", inventory_id=inventory, name="Кухня", created_by_user_id=user)
    seed(
        "inventory_items", inventory_id=inventory, room_id=room, name="Стол",
        created_by_user_id=user,
    )
    seed(
        "contract_invitations", contract_id=contract, created_by_user_id=user,
        recipient_phone_e164="+79990000902", token_hash=b"a" * 32, code_hmac=b"b" * 32,
        created_at=now, expires_at=now + timedelta(days=1),
    )
    return historical, ids


def test_historical_media_upgrade_and_downgrade(postgres_engine):
    with postgres_engine.connect() as connection:
        transaction = connection.begin()
        try:
            schema = f"media_history_{uuid4().hex}"
            connection.execute(CreateSchema(schema))
            connection.exec_driver_sql(f'SET LOCAL search_path TO "{schema}"')
            config = Config(str(BACKEND_DIR / "alembic.ini"))
            config.attributes["connection"] = connection
            command.upgrade(config, OLD)
            before = set(inspect(connection).get_table_names())
            metadata, ids = _historical_data(connection)
            command.upgrade(config, NEW)
            assert set(inspect(connection).get_table_names()) == before | {
                "media_files", "media_uploads",
            }
            command.downgrade(config, OLD)
            assert set(inspect(connection).get_table_names()) == before
            for name, row_id in ids.items():
                assert connection.scalar(select(metadata.tables[name].c.id)) == row_id
        finally:
            transaction.rollback()
