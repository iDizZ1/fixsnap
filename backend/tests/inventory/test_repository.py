from datetime import UTC, datetime
from uuid import uuid4

import pytest
from sqlalchemy import event

from app.core.exceptions import NotFoundError
from app.modules.contracts.enums import ContractRole, ContractStatus
from app.modules.inventory import repository
from tests.inventory.helpers import make_item, make_room


def test_read_tree_is_one_statement_and_ordered(db_session, inventory_scenario):
    s = inventory_scenario
    room_id, inventory_id = s.room.id, s.inventory.id
    first = make_item(db_session, s.room, s.owner, "Первый", sort_order=0)
    last = make_item(db_session, s.room, s.owner, "Последний", sort_order=9)
    expected_ids = sorted([s.item.id, first.id]) + [last.id]
    contract_id, actor_id = s.contract.id, s.owner.id
    db_session.flush()
    db_session.expire_all()
    statements = []
    connection = db_session.connection()

    def record(*args):
        statements.append(args[2])

    event.listen(connection, "before_cursor_execute", record)
    try:
        view = repository.get_accessible_inventory(db_session, contract_id, actor_id)
        assert view.my_role == ContractRole.OWNER
        assert view.contract_status == ContractStatus.DRAFT
        assert view.inventory.id == inventory_id and view.inventory.revision == 1
        rooms = view.inventory.rooms
        assert len(rooms) == 2 and rooms[0].id == room_id
        assert [item.id for item in rooms[0].items] == expected_ids
        assert len(rooms[1].items) == 1
    finally:
        event.remove(connection, "before_cursor_execute", record)
    assert len(statements) == 1


def test_access_query_uses_active_membership_not_property_manager(db_session, inventory_scenario):
    s = inventory_scenario
    assert repository.get_accessible_inventory(db_session, s.contract.id, s.outsider.id) is None
    assert repository.get_accessible_inventory(
        db_session, s.foreign_contract.id, s.owner.id,
    ) is None
    view = repository.get_accessible_inventory(db_session, s.contract.id, s.tenant.id)
    assert view.my_role == ContractRole.TENANT
    s.tenant.deactivated_at = datetime.now(UTC)
    db_session.flush()
    assert repository.get_accessible_inventory(db_session, s.contract.id, s.tenant.id) is None


def test_detail_queries_use_same_snapshot_and_scope(db_session, inventory_scenario):
    s = inventory_scenario
    view, room = repository.get_accessible_room(db_session, s.contract.id, s.owner.id, s.room.id)
    assert view.inventory.revision == 1 and [item.id for item in room.items] == [s.item.id]
    view, item = repository.get_accessible_item(db_session, s.contract.id, s.owner.id, s.item.id)
    assert view.inventory.id == s.inventory.id and item.room_id == s.room.id
    assert repository.get_accessible_room(
        db_session, s.contract.id, s.owner.id, s.foreign_room.id,
    ) is None
    assert repository.get_accessible_item(
        db_session, s.contract.id, s.owner.id, s.foreign_item.id,
    ) is None


def test_scoped_lookup_and_lists(db_session, inventory_scenario):
    s = inventory_scenario
    assert repository.get_inventory_for_contract(db_session, s.contract.id).id == s.inventory.id
    assert repository.get_room_for_inventory(db_session, s.inventory.id, s.room.id).id == s.room.id
    assert repository.get_item_for_inventory(db_session, s.inventory.id, s.item.id).id == s.item.id
    assert [r.id for r in repository.list_rooms(db_session, s.inventory.id)] == [
        s.room.id, s.other_room.id,
    ]
    assert [i.id for i in repository.list_room_items(db_session, s.inventory.id, s.room.id)] == [
        s.item.id,
    ]
    assert not repository.list_room_items(db_session, s.inventory.id, s.foreign_room.id)
    with pytest.raises(NotFoundError):
        repository.get_inventory_for_contract(db_session, uuid4())
    with pytest.raises(NotFoundError):
        repository.get_room_for_inventory(db_session, s.inventory.id, s.foreign_room.id)
    with pytest.raises(NotFoundError):
        repository.get_item_for_inventory(db_session, s.inventory.id, s.foreign_item.id)


def test_equal_sort_order_uses_id_as_tiebreaker(db_session, inventory_scenario):
    s = inventory_scenario
    new_room = make_room(db_session, s.inventory, s.owner)
    assert [r.id for r in repository.list_rooms(db_session, s.inventory.id)] == (
        sorted([s.room.id, new_room.id]) + [s.other_room.id]
    )
