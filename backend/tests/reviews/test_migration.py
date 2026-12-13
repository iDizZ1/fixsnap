"""Переход 0004 ↔ 0005 на исторических таблицах без ORM."""

from datetime import UTC, datetime
from uuid import uuid4

import pytest
from alembic.config import Config
from sqlalchemy import MetaData, Table, inspect, select
from sqlalchemy.exc import DBAPIError, IntegrityError
from sqlalchemy.schema import CreateSchema

from alembic import command
from app.core.config import BACKEND_DIR


def _insert(connection, table, **values):
    identifier = values.pop("id", uuid4())
    connection.execute(table.insert().values(id=identifier, **values))
    return identifier


def _base_rows(connection, historical):
    now = datetime.now(UTC)
    users = historical.tables["users"]
    owner = _insert(connection, users, phone_e164="+79990000701", phone_verified_at=now)
    tenant = _insert(connection, users, phone_e164="+79990000702", phone_verified_at=now)
    property_id = _insert(
        connection, historical.tables["properties"], manager_user_id=owner,
        city="Москва", address_line="Тестовая", timezone="Europe/Moscow",
    )
    contract = _insert(
        connection, historical.tables["contracts"], property_id=property_id,
        created_by_user_id=owner,
    )
    inventory = _insert(connection, historical.tables["inventories"], contract_id=contract)
    room = _insert(
        connection, historical.tables["inventory_rooms"], inventory_id=inventory,
        name="Кухня", created_by_user_id=owner,
    )
    item = _insert(
        connection, historical.tables["inventory_items"], inventory_id=inventory, room_id=room,
        name="Стол", created_by_user_id=owner, condition="GOOD",
    )
    return owner, tenant, contract, inventory, room, item, now


def _assert_constraint(connection, expected, action):
    with pytest.raises(IntegrityError) as error, connection.begin_nested():
        action()
    assert error.value.orig.diag.constraint_name == expected


def test_upgrade_and_downgrade_preserve_original_media(postgres_engine):
    with postgres_engine.connect() as connection:
        with connection.begin() as transaction:
            schema = f"review_history_{uuid4().hex}"
            connection.execute(CreateSchema(schema))
            connection.exec_driver_sql(f'SET LOCAL search_path TO "{schema}"')
            config = Config(str(BACKEND_DIR / "alembic.ini"))
            config.attributes["connection"] = connection
            command.upgrade(config, "0004_media")
            historical = MetaData()
            historical.reflect(bind=connection)
            old_tables = set(historical.tables)
            original_files = historical.tables["media_files"]
            original_uploads = historical.tables["media_uploads"]
            owner, tenant, contract, inventory, room, item, now = _base_rows(connection, historical)
            original_id, ready_id = uuid4(), uuid4()
            original_key = "images/media/original.jpg"
            original_values = {
                "actor_id": owner, "client_upload_id": uuid4(), "target_kind": "ROOM",
                "target_id": room, "contract_id": contract, "request_hash": "a" * 64,
                "media_id": original_id, "storage_key": original_key, "state": "READY",
                "result_revision": 2, "reserved_size_bytes": 100, "expected_sha256": "b" * 64,
                "write_outcome": "CONFIRMED", "attempt_token": uuid4(),
            }
            _insert(connection, original_uploads, id=ready_id, **original_values)
            original_photo = {
                "inventory_room_id": room, "uploaded_by_user_id": owner,
                "storage_key": original_key, "content_type": "image/jpeg",
                "size_bytes": 100, "width": 10, "height": 10, "source": "CAMERA",
                "sha256": "b" * 64, "received_at": now,
            }
            _insert(connection, original_files, id=original_id, **original_photo)
            expected_photo = connection.execute(select(original_files)).one()
            expected_upload = connection.execute(select(original_uploads)).one()

            command.upgrade(config, "0005_reviews")
            # Сравнение с актуальной ORM-схемой выполняет общая фикстура на head.
            # Здесь проверяем конкретный исторический переход независимо от новых ревизий.
            assert set(inspect(connection).get_table_names()) == old_tables | {
                "inventory_reviews", "item_reviews", "review_evidence_files",
            }
            version = connection.exec_driver_sql("SELECT version_num FROM alembic_version")
            assert version.scalar_one() == "0005_reviews"
            after = MetaData()
            reviews = Table("inventory_reviews", after, autoload_with=connection)
            positions = Table("item_reviews", after, autoload_with=connection)
            evidence = Table("review_evidence_files", after, autoload_with=connection)
            journal = after.tables["media_uploads"]
            files = Table("media_files", after, autoload_with=connection)
            review_values = {
                "inventory_id": inventory, "state": "OPEN", "round_number": 1,
                "submitted_by_user_id": owner, "submitted_revision": 3,
                "submitted_at": now, "rooms_snapshot": [],
            }
            review_id = _insert(connection, reviews, **review_values)
            _assert_constraint(connection, "ix_inventory_reviews_open", lambda: _insert(
                connection, reviews, **{**review_values, "round_number": 2},
            ))
            position_values = {
                "review_id": review_id, "item_id": item, "room_id": room,
                "origin": "EXISTING_ITEM", "status": "DISPUTED", "baseline": {"name": "Стол"},
                "room_snapshot": {}, "tenant_user_id": tenant, "tenant_decided_at": now,
                "tenant_comment": "Спор",
            }
            position_id = _insert(connection, positions, **position_values)
            _assert_constraint(connection, "uq_item_reviews_review_id_item_id", lambda: _insert(
                connection, positions, **position_values,
            ))
            _assert_constraint(connection, "ck_item_reviews_tenant_position", lambda: _insert(
                connection, positions, **{**position_values, "item_id": uuid4(),
                                          "tenant_comment": None},
            ))
            review_key = "images/media/dispute.jpg"
            review_photo_id = uuid4()
            _insert(connection, journal, **{
                **original_values, "actor_id": tenant, "client_upload_id": uuid4(),
                "target_kind": "ITEM", "target_id": item, "media_id": review_photo_id,
                "storage_key": review_key, "context": "REVIEW_DISPUTE", "review_id": review_id,
            })
            _assert_constraint(
                connection, "fk_media_files_id_storage_key_media_uploads", lambda: _insert(
                    connection, files, id=review_photo_id,
                    **{**original_photo, "storage_key": review_key},
                ),
            )
            evidence_values = {
                key: value for key, value in original_photo.items() if key != "inventory_room_id"
            }
            _assert_constraint(connection, "fk_review_evidence_upload", lambda: _insert(
                connection, evidence, id=uuid4(),
                **{**evidence_values, "storage_key": review_key, "item_review_id": position_id,
                   "review_id": review_id, "context": "REVIEW_DISPUTE"},
            ))
            _insert(
                connection, evidence, id=review_photo_id,
                **{**evidence_values, "storage_key": review_key, "uploaded_by_user_id": tenant},
                item_review_id=position_id, review_id=review_id, context="REVIEW_DISPUTE",
            )

            # Сначала открытый раунд, затем IN_REVIEW без открытого раунда:
            # оба состояния запрещают разрушительный откат до удаления таблиц.
            with pytest.raises(DBAPIError) as error, connection.begin_nested():
                command.downgrade(config, "0004_media")
            assert error.value.orig.sqlstate == "55000"
            assert connection.scalar(select(reviews.c.state)) == "OPEN"
            assert connection.scalar(select(evidence.c.id)) == review_photo_id

            connection.execute(reviews.update().where(reviews.c.id == review_id).values(
                state="RETURNED", returned_by_user_id=owner, returned_at=now,
                return_reason="Подготовка к откату",
            ))
            inventories = Table("inventories", after, autoload_with=connection)
            connection.execute(inventories.update().where(inventories.c.id == inventory).values(
                status="IN_REVIEW",
            ))
            with pytest.raises(DBAPIError) as error, connection.begin_nested():
                command.downgrade(config, "0004_media")
            assert error.value.orig.sqlstate == "55000"
            assert connection.scalar(select(evidence.c.id)) == review_photo_id
            connection.execute(inventories.update().where(inventories.c.id == inventory).values(
                status="DRAFT",
            ))

            command.downgrade(config, "0004_media")
            assert set(inspect(connection).get_table_names()) == old_tables
            assert connection.execute(select(original_files)).one() == expected_photo
            assert connection.execute(select(original_uploads)).one() == expected_upload
            assert not {"context", "review_id", "reserved_item_id"}.intersection(
                col["name"] for col in inspect(connection).get_columns("media_uploads")
            )
            assert [fk["name"] for fk in inspect(connection).get_foreign_keys("media_files")
                    if fk["referred_table"] == "media_uploads"] == [
                "fk_media_files_id_storage_key_media_uploads",
            ]
            transaction.rollback()
