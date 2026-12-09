"""Бизнес-операции с исходной описью договора."""

from collections.abc import Iterator
from contextlib import contextmanager
from uuid import UUID

from sqlalchemy.orm import Session

from app.core.exceptions import BusinessValidationError, NotFoundError, PermissionDeniedError
from app.modules.contracts.permissions import (
    ContractPermission,
    get_allowed_actions_for_state,
    require_contract_permission,
)
from app.modules.inventory import repository, revisions
from app.modules.inventory.models import Inventory, InventoryItem, InventoryRoom
from app.modules.inventory.repository import InventoryView
from app.modules.inventory.schemas import (
    InventoryDetails,
    ItemCreate,
    ItemDetails,
    ItemResult,
    ItemUpdate,
    OrderUpdate,
    RevisionResult,
    RoomCreate,
    RoomDetails,
    RoomResult,
    RoomSummary,
    RoomUpdate,
)
from app.modules.users.models import User


def _read_actions(view: InventoryView) -> tuple[ContractPermission, ...]:
    # Проверяем именно тот снимок, из которого собираем ответ, а не только
    # результат предварительной проверки. Это важно при возврате описи в DRAFT.
    actions = get_allowed_actions_for_state(
        view.my_role, view.contract_status, view.inventory.status,
    )
    if ContractPermission.READ_INVENTORY not in actions:
        raise PermissionDeniedError("Опись недоступна для просмотра")
    return actions


def _require_read(db: Session, contract_id: UUID, actor_id: UUID) -> None:
    require_contract_permission(db, contract_id, actor_id, ContractPermission.READ_INVENTORY)


def get_inventory(db: Session, actor: User, contract_id: UUID) -> InventoryDetails:
    actor_id = actor.id
    _require_read(db, contract_id, actor_id)
    view = repository.get_accessible_inventory(db, contract_id, actor_id)
    if view is None:
        raise NotFoundError("Опись не найдена")
    actions = _read_actions(view)
    inventory = view.inventory
    return InventoryDetails(
        id=inventory.id, contract_id=inventory.contract_id, status=inventory.status,
        revision=inventory.revision, locked_at=inventory.locked_at,
        created_at=inventory.created_at, updated_at=inventory.updated_at,
        can_edit=ContractPermission.EDIT_INVENTORY in actions,
        rooms=[RoomDetails.model_validate(room) for room in inventory.rooms],
    )


def get_room(db: Session, actor: User, contract_id: UUID, room_id: UUID) -> RoomResult:
    actor_id = actor.id
    _require_read(db, contract_id, actor_id)
    result = repository.get_accessible_room(db, contract_id, actor_id, room_id)
    if result is None:
        raise NotFoundError("Комната не найдена")
    view, room = result
    _read_actions(view)
    return RoomResult(
        room=RoomDetails.model_validate(room), inventory_revision=view.inventory.revision,
    )


@contextmanager
def _edit(
    db: Session, actor: User, contract_id: UUID, expected_revision: int,
) -> Iterator[Inventory]:
    # Ответ строится до commit, но покидает сервис только после его успеха.
    try:
        inventory = revisions.lock_inventory_for_edit(db, contract_id, actor.id, expected_revision)
        yield inventory
        db.commit()
    except Exception:
        db.rollback()
        raise


def _save_revision(db: Session, inventory: Inventory) -> int:
    revision = revisions.bump_inventory_revision(inventory)
    db.flush()
    return revision


def _room_details(db: Session, room: InventoryRoom) -> RoomDetails:
    # Не используем потенциально устаревшую коллекцию ORM после записи.
    items = repository.list_room_items(db, room.inventory_id, room.id)
    return RoomDetails(**RoomSummary.model_validate(room).model_dump(), items=items)


def add_room(db: Session, actor: User, contract_id: UUID, data: RoomCreate) -> RoomResult:
    with _edit(db, actor, contract_id, data.expected_revision) as inventory:
        room = InventoryRoom(
            inventory_id=inventory.id, created_by_user_id=actor.id,
            **data.model_dump(exclude={"expected_revision"}),
        )
        db.add(room)
        revision = _save_revision(db, inventory)
        return RoomResult(room=_room_details(db, room), inventory_revision=revision)


def update_room(
    db: Session, actor: User, contract_id: UUID, room_id: UUID, data: RoomUpdate,
) -> RoomResult:
    with _edit(db, actor, contract_id, data.expected_revision) as inventory:
        room = repository.get_room_for_inventory(db, inventory.id, room_id, lock=True)
        changes = data.model_dump(exclude_unset=True, exclude={"expected_revision"})
        for field, value in changes.items():
            setattr(room, field, value)
        revision = _save_revision(db, inventory)
        return RoomResult(room=_room_details(db, room), inventory_revision=revision)


def delete_draft_room(
    db: Session, actor: User, contract_id: UUID, room_id: UUID, expected_revision: int,
) -> RevisionResult:
    with _edit(db, actor, contract_id, expected_revision) as inventory:
        room = repository.get_room_for_inventory(db, inventory.id, room_id, lock=True)
        # FK предмета имеет RESTRICT. Удаляем детей до комнаты, без SQL CASCADE.
        # На этапе Media API здесь нужна проверка активных фото обеих целей.
        for item in repository.list_room_items(db, inventory.id, room.id, lock=True):
            db.delete(item)
        db.flush()
        db.delete(room)
        return RevisionResult(inventory_revision=_save_revision(db, inventory))


def get_item(db: Session, actor: User, contract_id: UUID, item_id: UUID) -> ItemResult:
    actor_id = actor.id
    _require_read(db, contract_id, actor_id)
    result = repository.get_accessible_item(db, contract_id, actor_id, item_id)
    if result is None:
        raise NotFoundError("Предмет не найден")
    view, item = result
    _read_actions(view)
    return ItemResult(
        item=ItemDetails.model_validate(item), inventory_revision=view.inventory.revision,
    )


def add_item(
    db: Session, actor: User, contract_id: UUID, room_id: UUID, data: ItemCreate,
) -> ItemResult:
    with _edit(db, actor, contract_id, data.expected_revision) as inventory:
        room = repository.get_room_for_inventory(db, inventory.id, room_id, lock=True)
        item = InventoryItem(
            inventory_id=inventory.id, room_id=room.id, created_by_user_id=actor.id,
            **data.model_dump(exclude={"expected_revision"}),
        )
        db.add(item)
        revision = _save_revision(db, inventory)
        return ItemResult(item=ItemDetails.model_validate(item), inventory_revision=revision)


def update_item(
    db: Session, actor: User, contract_id: UUID, item_id: UUID, data: ItemUpdate,
) -> ItemResult:
    with _edit(db, actor, contract_id, data.expected_revision) as inventory:
        item = repository.get_item_for_inventory(db, inventory.id, item_id, lock=True)
        changes = data.model_dump(exclude_unset=True, exclude={"expected_revision"})
        for field, value in changes.items():
            setattr(item, field, value)
        revision = _save_revision(db, inventory)
        return ItemResult(item=ItemDetails.model_validate(item), inventory_revision=revision)


def delete_draft_item(
    db: Session, actor: User, contract_id: UUID, item_id: UUID, expected_revision: int,
) -> RevisionResult:
    with _edit(db, actor, contract_id, expected_revision) as inventory:
        item = repository.get_item_for_inventory(db, inventory.id, item_id, lock=True)
        # На этапе Media API запрещаем удаление цели при наличии активных фото.
        db.delete(item)
        return RevisionResult(inventory_revision=_save_revision(db, inventory))


def _reorder(
    rows: list[InventoryRoom] | list[InventoryItem], ordered_ids: list[UUID],
) -> None:
    by_id = {row.id: row for row in rows}
    # Принимаем полный список соседей. Не раскрываем, существует ли чужой ID.
    if len(ordered_ids) != len(rows) or set(ordered_ids) != set(by_id):
        raise BusinessValidationError("Передайте все идентификаторы текущего списка без повторов")
    for position, row_id in enumerate(ordered_ids):
        by_id[row_id].sort_order = position


def reorder_rooms(
    db: Session, actor: User, contract_id: UUID, data: OrderUpdate,
) -> RevisionResult:
    with _edit(db, actor, contract_id, data.expected_revision) as inventory:
        _reorder(repository.list_rooms(db, inventory.id, lock=True), data.ordered_ids)
        return RevisionResult(inventory_revision=_save_revision(db, inventory))


def reorder_room_items(
    db: Session, actor: User, contract_id: UUID, room_id: UUID, data: OrderUpdate,
) -> RevisionResult:
    with _edit(db, actor, contract_id, data.expected_revision) as inventory:
        room = repository.get_room_for_inventory(db, inventory.id, room_id, lock=True)
        rows = repository.list_room_items(db, inventory.id, room.id, lock=True)
        _reorder(rows, data.ordered_ids)
        return RevisionResult(inventory_revision=_save_revision(db, inventory))
