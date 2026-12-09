"""Конкурентные операции проверяются только на настоящем PostgreSQL."""

from concurrent.futures import ThreadPoolExecutor
from threading import Barrier, Event
from unittest.mock import Mock

import pytest
from sqlalchemy import event, text
from sqlalchemy.orm import Session

from app.core.exceptions import InvalidStateError, RevisionConflictError
from app.modules.contracts import service as contract_service
from app.modules.contracts.models import Contract
from app.modules.inventory import repository, revisions, service
from app.modules.inventory.enums import InventoryStatus
from app.modules.inventory.models import Inventory, InventoryItem, InventoryRoom
from app.modules.inventory.schemas import ItemUpdate, RoomUpdate
from app.modules.users.models import User
from tests.inventory.helpers import make_contract, make_room, make_scenario


def _limit_wait(db: Session) -> None:
    db.execute(text("SET LOCAL lock_timeout = '10s'"))
    db.execute(text("SET LOCAL statement_timeout = '15s'"))


def test_concurrent_room_and_item_changes_have_one_winner(concurrent_auth_engine):
    engine = concurrent_auth_engine
    with Session(engine) as db:
        s = make_scenario(db)
        actor_id, contract_id, inventory_id = s.owner.id, s.contract.id, s.inventory.id
        room_id, item_id = s.room.id, s.item.id
        db.commit()
    ready = Barrier(2, timeout=15)

    def perform(target):
        with Session(engine) as db:
            _limit_wait(db)
            actor = db.get(User, actor_id)
            # Оба устройства читают одну исходную ревизию до попытки записи.
            assert db.get(Inventory, inventory_id).revision == 1
            ready.wait()
            try:
                if target == "room":
                    result = service.update_room(db, actor, contract_id, room_id, RoomUpdate(
                        expected_revision=1, name="Гостиная",
                    ))
                else:
                    result = service.update_item(db, actor, contract_id, item_id, ItemUpdate(
                        expected_revision=1, name="Новый стол",
                    ))
                return target, result.inventory_revision
            except RevisionConflictError as error:
                return "conflict", error.details["current_revision"]

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(perform, ["room", "item"]))
    assert results in ([("room", 2), ("conflict", 2)], [("conflict", 2), ("item", 2)])
    with Session(engine) as db:
        assert db.get(Inventory, inventory_id).revision == 2
        assert db.get(InventoryRoom, room_id).name == (
            "Гостиная" if results[0][0] == "room" else "Кухня"
        )
        assert db.get(InventoryItem, item_id).name == (
            "Новый стол" if results[1][0] == "item" else "Стол"
        )


@pytest.mark.parametrize("transition", ["cancel", "review"])
def test_waiting_writer_rechecks_state_after_root_lock(concurrent_auth_engine, transition):
    engine = concurrent_auth_engine
    with Session(engine) as db:
        s = make_scenario(db)
        # Для настоящей отмены нужен договор без присоединившегося арендатора.
        contract = make_contract(db, s.property, s.owner)
        room = make_room(db, contract.inventory, s.owner)
        actor_id, contract_id = s.owner.id, contract.id
        inventory_id, room_id = contract.inventory.id, room.id
        db.commit()
    attempting_lock = Event()

    def edit():
        with Session(engine) as db:
            _limit_wait(db)
            actor = db.get(User, actor_id)
            connection = db.connection()

            def before_lock(_conn, _cursor, statement, _params, _context, _many):
                sql = statement.upper()
                if "FOR UPDATE" in sql and "CONTRACTS" in sql:
                    attempting_lock.set()

            event.listen(connection, "before_cursor_execute", before_lock)
            try:
                service.update_room(db, actor, contract_id, room_id, RoomUpdate(
                    expected_revision=1, name="Не менять",
                ))
            except InvalidStateError as error:
                return error.code
            finally:
                event.remove(connection, "before_cursor_execute", before_lock)
            pytest.fail("Запись после перехода состояния не должна пройти")

    with ThreadPoolExecutor(max_workers=1) as pool:
        with Session(engine) as db:
            _limit_wait(db)
            db.get(Contract, contract_id, with_for_update=True)
            future = pool.submit(edit)
            assert attempting_lock.wait(10), "Запись не дошла до блокировки договора"
            if transition == "cancel":
                contract_service.cancel_contract_draft(db, db.get(User, actor_id), contract_id)
            else:
                # Имитация будущего сервиса согласования (этап 5), а не готовый API.
                inventory = repository.get_inventory_for_contract(db, contract_id, lock=True)
                inventory.status = InventoryStatus.IN_REVIEW
                db.commit()
        assert future.result(timeout=15) == "INVALID_STATE"
    with Session(engine) as db:
        assert db.get(Inventory, inventory_id).revision == 1
        assert db.get(InventoryRoom, room_id).name == "Кухня"


def test_read_tree_and_revision_share_statement_snapshot(concurrent_auth_engine):
    engine = concurrent_auth_engine
    with Session(engine) as db:
        s = make_scenario(db)
        actor_id, contract_id, item_id = s.owner.id, s.contract.id, s.item.id
        db.commit()
    snapshot_taken = Event()
    writer_finished = Event()

    def read():
        with Session(engine) as db:
            _limit_wait(db)
            actor = db.get(User, actor_id)
            connection = db.connection()

            def after_tree(_conn, _cursor, statement, _params, _context, _many):
                sql = statement.lower()
                if "inventory_rooms" in sql and "inventory_items" in sql:
                    snapshot_taken.set()
                    assert writer_finished.wait(15), "Параллельная запись не завершилась"

            event.listen(connection, "after_cursor_execute", after_tree)
            try:
                return service.get_inventory(db, actor, contract_id)
            finally:
                event.remove(connection, "after_cursor_execute", after_tree)

    with ThreadPoolExecutor(max_workers=1) as pool:
        future = pool.submit(read)
        try:
            assert snapshot_taken.wait(10), "Чтение дерева не дошло до SELECT"
            with Session(engine) as db:
                _limit_wait(db)
                service.update_item(db, db.get(User, actor_id), contract_id, item_id, ItemUpdate(
                    expected_revision=1, name="Изменённый стол",
                ))
        finally:
            writer_finished.set()
        old = future.result(timeout=15)
    assert old.revision == 1 and old.rooms[0].items[0].name == "Стол"
    with Session(engine) as db:
        new = service.get_inventory(db, db.get(User, actor_id), contract_id)
        assert new.revision == 2 and new.rooms[0].items[0].name == "Изменённый стол"


def test_revision_helpers_are_transaction_neutral(concurrent_auth_engine):
    engine = concurrent_auth_engine
    with Session(engine) as db:
        s = make_scenario(db)
        actor_id, contract_id, inventory_id, item_id = (
            s.owner.id, s.contract.id, s.inventory.id, s.item.id,
        )
        db.commit()
    # Будущий Media API будет использовать этот же протокол в своей транзакции.
    # Здесь изменяем существующий предмет, не создавая временных таблиц Media.
    with Session(engine) as writer:
        inventory = revisions.lock_editable_inventory(writer, contract_id, actor_id)
        revisions.check_inventory_revision(inventory, 1)
        item = repository.get_item_for_inventory(writer, inventory.id, item_id, lock=True)
        item.name = "Проверка общей транзакции"
        assert revisions.bump_inventory_revision(inventory) == 2
        writer.flush()
        with Session(engine) as reader:
            assert reader.get(Inventory, inventory_id).revision == 1
            assert reader.get(InventoryItem, item_id).name == "Стол"
        writer.commit()
    with Session(engine) as reader:
        assert reader.get(Inventory, inventory_id).revision == 2
        assert reader.get(InventoryItem, item_id).name == "Проверка общей транзакции"
        with pytest.raises(RevisionConflictError):
            actor = reader.get(User, actor_id)
            service.update_item(reader, actor, contract_id, item_id, ItemUpdate(
                expected_revision=1, name="Устаревшее изменение",
            ))


def test_rollback_of_room_delete_visible_to_independent_connection(
    concurrent_auth_engine, monkeypatch,
):
    engine = concurrent_auth_engine
    with Session(engine) as db:
        s = make_scenario(db)
        actor_id, contract_id, inventory_id = s.owner.id, s.contract.id, s.inventory.id
        room_id, item_id = s.room.id, s.item.id
        db.commit()
    with Session(engine) as writer:
        monkeypatch.setattr(writer, "commit", Mock(side_effect=RuntimeError("Тестовый сбой")))
        with pytest.raises(RuntimeError, match="Тестовый сбой"):
            service.delete_draft_room(writer, writer.get(User, actor_id), contract_id, room_id, 1)
    with Session(engine) as reader:
        assert reader.get(Inventory, inventory_id).revision == 1
        assert reader.get(InventoryRoom, room_id) is not None
        assert reader.get(InventoryItem, item_id) is not None
