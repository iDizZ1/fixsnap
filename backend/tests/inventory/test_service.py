from datetime import UTC, datetime
from unittest.mock import Mock
from uuid import uuid4

import pytest
from sqlalchemy import select

from app.core.exceptions import InvalidStateError, NotFoundError, PermissionDeniedError
from app.modules.inventory import repository, service
from app.modules.inventory.enums import InventoryStatus
from app.modules.inventory.models import InventoryItem, InventoryRoom
from app.modules.inventory.schemas import RoomCreate, RoomUpdate
from tests.inventory.helpers import make_item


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
    assert created.room.inventory_id == s.inventory.id and created.room.created_by_user_id == s.owner.id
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
