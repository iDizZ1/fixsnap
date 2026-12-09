from datetime import UTC, datetime
from unittest.mock import Mock
from uuid import uuid4

import pytest
from sqlalchemy import select

from app.core.exceptions import (
    BusinessValidationError,
    InvalidStateError,
    NotFoundError,
    PermissionDeniedError,
    RevisionConflictError,
)
from app.modules.inventory import repository, service
from app.modules.inventory.enums import InventoryStatus, ItemCondition
from app.modules.inventory.models import InventoryItem, InventoryRoom
from app.modules.inventory.schemas import (
    MAX_REVISION,
    ItemCreate,
    ItemUpdate,
    OrderUpdate,
    RoomCreate,
    RoomUpdate,
)
from tests.inventory.helpers import make_item, make_room


def test_read_tree_and_room(db_session, inventory_scenario):
    s = inventory_scenario
    result = service.get_inventory(db_session, s.owner, s.contract.id)
    assert result.id == s.inventory.id and result.contract_id == s.contract.id
    assert result.can_edit and result.revision == 1 and result.status == InventoryStatus.DRAFT
    assert [r.id for r in result.rooms] == [s.room.id, s.other_room.id]
    assert result.rooms[0].items[0].id == s.item.id
    room = service.get_room(db_session, s.owner, s.contract.id, s.room.id)
    assert room.room == result.rooms[0] and room.inventory_revision == result.revision


@pytest.mark.parametrize("status", [InventoryStatus.IN_REVIEW, InventoryStatus.LOCKED])
def test_review_inventory_is_readable_but_not_editable(db_session, inventory_scenario, status):
    s = inventory_scenario
    s.inventory.status = status
    if status == InventoryStatus.LOCKED:
        s.inventory.locked_at = datetime.now(UTC)
    db_session.commit()
    for actor in (s.owner, s.tenant):
        result = service.get_inventory(db_session, actor, s.contract.id)
        assert result.status == status and not result.can_edit and result.revision == 1
    with pytest.raises(InvalidStateError):
        service.add_room(db_session, s.owner, s.contract.id, RoomCreate(
            expected_revision=1, name="Комната",
        ))


def test_draft_reads_require_owner_and_membership(db_session, inventory_scenario):
    s = inventory_scenario
    with pytest.raises(PermissionDeniedError):
        service.get_inventory(db_session, s.tenant, s.contract.id)
    with pytest.raises(NotFoundError):
        service.get_inventory(db_session, s.outsider, s.contract.id)
    with pytest.raises(NotFoundError):
        service.get_inventory(db_session, s.owner, s.foreign_contract.id)
    with pytest.raises(NotFoundError):
        service.get_room(db_session, s.owner, s.contract.id, s.foreign_room.id)


def test_recheck_read_permissions_on_snapshot(db_session, inventory_scenario, monkeypatch):
    s = inventory_scenario
    # Имитируем возврат из IN_REVIEW в DRAFT между предварительной проверкой
    # и SELECT дерева. Реальный переход состояния будет реализован в этапе 5.
    monkeypatch.setattr(service, "_require_read", Mock())
    with pytest.raises(PermissionDeniedError):
        service.get_inventory(db_session, s.tenant, s.contract.id)
    with pytest.raises(PermissionDeniedError):
        service.get_room(db_session, s.tenant, s.contract.id, s.room.id)


def test_add_and_patch_room(db_session, inventory_scenario):
    s = inventory_scenario
    created = service.add_room(db_session, s.owner, s.contract.id, RoomCreate(
        expected_revision=1, name="  Ванная  ", kind="bathroom", sort_order=5,
    ))
    assert created.inventory_revision == 2
    assert created.room.name == "Ванная" and created.room.items == []
    assert created.room.inventory_id == s.inventory.id
    assert created.room.created_by_user_id == s.owner.id
    updated = service.update_room(db_session, s.owner, s.contract.id, created.room.id, RoomUpdate(
        expected_revision=2, kind=None, name="Санузел",
    ))
    assert updated.inventory_revision == 3 and updated.room.name == "Санузел"
    assert updated.room.kind is None and updated.room.sort_order == 5
    assert service.get_room(db_session, s.owner, s.contract.id, created.room.id) == updated


def test_update_room_preserves_items(db_session, inventory_scenario):
    s = inventory_scenario
    result = service.update_room(db_session, s.owner, s.contract.id, s.room.id, RoomUpdate(
        expected_revision=1, name="Гостиная",
    ))
    assert result.room.name == "Гостиная" and result.inventory_revision == 2
    assert [item.id for item in result.room.items] == [s.item.id]


def test_delete_room_and_items_once(db_session, inventory_scenario):
    s = inventory_scenario
    room_id, item_id, other_item_id = s.room.id, s.item.id, s.other_item.id
    extra = make_item(db_session, s.room, s.owner, "Стул")
    extra_id = extra.id
    db_session.commit()
    # Заранее загружаем коллекцию, чтобы проверить отсутствие проблем с identity map.
    assert len(s.room.items) == 2
    result = service.delete_draft_room(db_session, s.owner, s.contract.id, room_id, 1)
    assert result.inventory_revision == 2
    assert db_session.get(InventoryRoom, room_id) is None
    assert db_session.get(InventoryItem, item_id) is None
    assert db_session.get(InventoryItem, extra_id) is None
    assert db_session.get(InventoryItem, other_item_id) is not None
    tree = service.get_inventory(db_session, s.owner, s.contract.id)
    assert tree.revision == 2 and len(tree.rooms) == 1


@pytest.mark.parametrize("target", ["foreign_room", "missing"])
def test_room_mutations_are_scoped(db_session, inventory_scenario, target):
    s = inventory_scenario
    room_id = s.foreign_room.id if target == "foreign_room" else uuid4()
    with pytest.raises(NotFoundError):
        service.update_room(db_session, s.owner, s.contract.id, room_id, RoomUpdate(
            expected_revision=1, name="Не менять",
        ))
    with pytest.raises(NotFoundError):
        service.delete_draft_room(db_session, s.owner, s.contract.id, room_id, 1)
    assert s.inventory.revision == 1
    assert s.foreign_room.name == "Кухня"


def test_rollback_restores_room_items_and_revision(db_session, inventory_scenario, monkeypatch):
    s = inventory_scenario
    room_id, item_id, inventory_id = s.room.id, s.item.id, s.inventory.id
    monkeypatch.setattr(db_session, "commit", Mock(side_effect=RuntimeError("Тестовый сбой")))
    with pytest.raises(RuntimeError, match="Тестовый сбой"):
        service.delete_draft_room(db_session, s.owner, s.contract.id, room_id, 1)
    assert db_session.scalar(select(InventoryRoom.id).where(InventoryRoom.id == room_id)) == room_id
    assert db_session.scalar(select(InventoryItem.id).where(InventoryItem.id == item_id)) == item_id
    assert repository.get_inventory_for_contract(db_session, s.contract.id).id == inventory_id
    assert s.inventory.revision == 1


def test_create_item_defaults_and_author(db_session, inventory_scenario):
    s = inventory_scenario
    result = service.add_item(db_session, s.owner, s.contract.id, s.room.id, ItemCreate(
        expected_revision=1, name="  Холодильник  ",
    ))
    assert result.inventory_revision == 2 and result.item.name == "Холодильник"
    assert result.item.condition is None and result.item.description is None
    assert result.item.inventory_id == s.inventory.id and result.item.room_id == s.room.id
    assert result.item.created_by_user_id == s.owner.id
    assert service.get_item(db_session, s.owner, s.contract.id, result.item.id) == result
    room = service.get_room(db_session, s.owner, s.contract.id, s.room.id)
    assert {item.id for item in room.room.items} == {s.item.id, result.item.id}
    assert room.inventory_revision == 2


def test_patch_item_and_clear_optional_fields(db_session, inventory_scenario):
    s = inventory_scenario
    result = service.update_item(db_session, s.owner, s.contract.id, s.item.id, ItemUpdate(
        expected_revision=1, name="Стол обеденный", category="Мебель",
        condition=ItemCondition.DAMAGED, description="Царапина", sort_order=3,
    ))
    assert result.inventory_revision == 2 and result.item.condition == ItemCondition.DAMAGED
    cleared = service.update_item(db_session, s.owner, s.contract.id, s.item.id, ItemUpdate(
        expected_revision=2, category=None, condition=None, description=None,
    ))
    assert cleared.inventory_revision == 3 and cleared.item.name == "Стол обеденный"
    assert cleared.item.sort_order == 3 and cleared.item.room_id == s.room.id
    assert cleared.item.category is cleared.item.condition is cleared.item.description is None
    assert cleared.item.created_by_user_id == s.owner.id


def test_delete_item_preserves_siblings_and_room(db_session, inventory_scenario):
    s = inventory_scenario
    item_id, room_id = s.item.id, s.room.id
    result = service.delete_draft_item(db_session, s.owner, s.contract.id, item_id, 1)
    assert result.inventory_revision == 2
    assert db_session.get(InventoryItem, item_id) is None
    assert db_session.get(InventoryRoom, room_id) is not None
    assert service.get_room(db_session, s.owner, s.contract.id, room_id).room.items == []
    sibling = service.get_item(db_session, s.owner, s.contract.id, s.other_item.id)
    assert sibling.inventory_revision == 2
    with pytest.raises(NotFoundError):
        service.delete_draft_item(db_session, s.owner, s.contract.id, item_id, 2)
    assert s.inventory.revision == 2


def test_item_operations_never_cross_contract_scope(db_session, inventory_scenario):
    s = inventory_scenario
    with pytest.raises(NotFoundError):
        service.add_item(db_session, s.owner, s.contract.id, s.foreign_room.id, ItemCreate(
            expected_revision=1, name="Не создавать",
        ))
    with pytest.raises(NotFoundError):
        service.get_item(db_session, s.owner, s.contract.id, s.foreign_item.id)
    with pytest.raises(NotFoundError):
        service.update_item(db_session, s.owner, s.contract.id, s.foreign_item.id, ItemUpdate(
            expected_revision=1, name="Не менять",
        ))
    with pytest.raises(NotFoundError):
        service.delete_draft_item(db_session, s.owner, s.contract.id, s.foreign_item.id, 1)
    assert s.foreign_item.name == "Стол" and s.inventory.revision == 1
    assert s.foreign_contract.inventory.revision == 1


def test_item_read_follows_same_permissions(db_session, inventory_scenario):
    s = inventory_scenario
    with pytest.raises(PermissionDeniedError):
        service.get_item(db_session, s.tenant, s.contract.id, s.item.id)
    s.inventory.status = InventoryStatus.IN_REVIEW
    db_session.commit()
    assert service.get_item(db_session, s.tenant, s.contract.id, s.item.id).item.id == s.item.id
    with pytest.raises(PermissionDeniedError):
        service.update_item(db_session, s.tenant, s.contract.id, s.item.id, ItemUpdate(
            expected_revision=1, name="Не менять",
        ))
    assert s.inventory.revision == 1


def test_room_and_item_changes_share_revision(db_session, inventory_scenario):
    s = inventory_scenario
    service.update_room(db_session, s.owner, s.contract.id, s.room.id, RoomUpdate(
        expected_revision=1, name="Комната",
    ))
    with pytest.raises(RevisionConflictError) as caught:
        service.update_item(db_session, s.owner, s.contract.id, s.item.id, ItemUpdate(
            expected_revision=1, name="Не менять",
        ))
    assert caught.value.details == {"current_revision": 2}
    assert s.item.name == "Стол" and s.inventory.revision == 2
    updated = service.update_item(db_session, s.owner, s.contract.id, s.item.id, ItemUpdate(
        expected_revision=2, name="Новый стол",
    ))
    assert updated.inventory_revision == 3


def test_item_commit_failure_rolls_back_payload_and_revision(
    db_session, inventory_scenario, monkeypatch,
):
    s = inventory_scenario
    monkeypatch.setattr(db_session, "commit", Mock(side_effect=RuntimeError("Тестовый сбой")))
    with pytest.raises(RuntimeError, match="Тестовый сбой"):
        service.update_item(db_session, s.owner, s.contract.id, s.item.id, ItemUpdate(
            expected_revision=1, name="Не сохранять",
        ))
    assert s.item.name == "Стол" and s.inventory.revision == 1


def test_revision_overflow_rolls_back_edit(db_session, inventory_scenario):
    s = inventory_scenario
    s.inventory.revision = MAX_REVISION
    db_session.commit()
    with pytest.raises(InvalidStateError):
        service.update_item(db_session, s.owner, s.contract.id, s.item.id, ItemUpdate(
            expected_revision=MAX_REVISION, name="Не менять",
        ))
    assert s.item.name == "Стол" and s.inventory.revision == MAX_REVISION


def test_reorder_rooms_updates_dense_order_once(db_session, inventory_scenario):
    s = inventory_scenario
    room = make_room(db_session, s.inventory, s.owner, "Коридор", sort_order=100)
    room_ids = [room.id, s.other_room.id, s.room.id]
    db_session.commit()
    result = service.reorder_rooms(db_session, s.owner, s.contract.id, OrderUpdate(
        expected_revision=1, ordered_ids=room_ids,
    ))
    assert result.inventory_revision == 2
    tree = service.get_inventory(db_session, s.owner, s.contract.id)
    assert [r.id for r in tree.rooms] == room_ids
    assert [r.sort_order for r in tree.rooms] == [0, 1, 2]
    assert s.foreign_room.sort_order == 0


def test_reorder_items_is_limited_to_room(db_session, inventory_scenario):
    s = inventory_scenario
    item = make_item(db_session, s.room, s.owner, "Стул", sort_order=9)
    item_ids = [item.id, s.item.id]
    db_session.commit()
    result = service.reorder_room_items(db_session, s.owner, s.contract.id, s.room.id, OrderUpdate(
        expected_revision=1, ordered_ids=item_ids,
    ))
    assert result.inventory_revision == 2
    room = service.get_room(db_session, s.owner, s.contract.id, s.room.id).room
    assert [i.id for i in room.items] == item_ids
    assert [i.sort_order for i in room.items] == [0, 1]
    assert s.other_item.sort_order == 0


@pytest.mark.parametrize("invalid", ["missing", "foreign", "unknown", "extra"])
def test_reorder_requires_exact_room_set(db_session, inventory_scenario, invalid):
    s = inventory_scenario
    ordered_ids = {
        "missing": [s.room.id],
        "foreign": [s.room.id, s.foreign_room.id],
        "unknown": [s.room.id, uuid4()],
        "extra": [s.room.id, s.other_room.id, uuid4()],
    }[invalid]
    with pytest.raises(BusinessValidationError):
        service.reorder_rooms(db_session, s.owner, s.contract.id, OrderUpdate(
            expected_revision=1, ordered_ids=ordered_ids,
        ))
    assert s.inventory.revision == 1 and s.room.sort_order == 0 and s.other_room.sort_order == 1


@pytest.mark.parametrize("target", ["other_item", "foreign_item"])
def test_item_order_rejects_ids_from_other_rooms(db_session, inventory_scenario, target):
    s = inventory_scenario
    with pytest.raises(BusinessValidationError):
        service.reorder_room_items(db_session, s.owner, s.contract.id, s.room.id, OrderUpdate(
            expected_revision=1, ordered_ids=[getattr(s, target).id],
        ))
    assert s.inventory.revision == 1 and s.item.sort_order == 0


def test_order_empty_room_and_repeat_require_current_revision(db_session, inventory_scenario):
    s = inventory_scenario
    empty = make_room(db_session, s.inventory, s.owner, "Пустая")
    db_session.commit()
    assert service.reorder_room_items(db_session, s.owner, s.contract.id, empty.id, OrderUpdate(
        expected_revision=1, ordered_ids=[],
    )).inventory_revision == 2
    with pytest.raises(RevisionConflictError):
        service.reorder_room_items(db_session, s.owner, s.contract.id, empty.id, OrderUpdate(
            expected_revision=1, ordered_ids=[],
        ))
    assert s.inventory.revision == 2


def test_reorder_rollback_restores_all_positions(db_session, inventory_scenario, monkeypatch):
    s = inventory_scenario
    monkeypatch.setattr(db_session, "commit", Mock(side_effect=RuntimeError("Тестовый сбой")))
    with pytest.raises(RuntimeError, match="Тестовый сбой"):
        service.reorder_rooms(db_session, s.owner, s.contract.id, OrderUpdate(
            expected_revision=1, ordered_ids=[s.other_room.id, s.room.id],
        ))
    assert s.inventory.revision == 1 and s.room.sort_order == 0 and s.other_room.sort_order == 1
