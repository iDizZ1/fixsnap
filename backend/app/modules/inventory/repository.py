"""Запросы к исходной описи; транзакциями управляет вызывающий сервис."""

from dataclasses import dataclass
from uuid import UUID

from sqlalchemy import Select, select
from sqlalchemy.orm import Session, joinedload

from app.core.exceptions import NotFoundError
from app.modules.contracts.enums import ContractRole, ContractStatus
from app.modules.contracts.models import Contract, ContractParticipant
from app.modules.inventory.models import Inventory, InventoryItem, InventoryRoom
from app.modules.users.models import User


@dataclass(frozen=True)
class InventoryView:
    inventory: Inventory
    contract_status: ContractStatus
    my_role: ContractRole


def _access_query(contract_id: UUID, actor_id: UUID) -> Select:
    # Роль, статус договора, опись и её содержимое читаются в одном SQL-снимке.
    return (
        select(Inventory, Contract.lifecycle_status, ContractParticipant.role)
        .join(Contract, Contract.id == Inventory.contract_id)
        .join(ContractParticipant, ContractParticipant.contract_id == Contract.id)
        .join(User, User.id == ContractParticipant.user_id)
        .where(
            Contract.id == contract_id,
            ContractParticipant.user_id == actor_id,
            User.deactivated_at.is_(None),
        )
        .execution_options(populate_existing=True)
    )


def get_accessible_inventory(
    db: Session, contract_id: UUID, actor_id: UUID,
) -> InventoryView | None:
    """Загружает дерево одним SELECT, включая ревизию и роль участника."""
    statement = _access_query(contract_id, actor_id).options(
        joinedload(Inventory.rooms).joinedload(InventoryRoom.items),
    )
    row = db.execute(statement).unique().one_or_none()
    return InventoryView(*row) if row is not None else None


def get_accessible_room(
    db: Session, contract_id: UUID, actor_id: UUID, room_id: UUID,
) -> tuple[InventoryView, InventoryRoom] | None:
    statement = (
        _access_query(contract_id, actor_id)
        .add_columns(InventoryRoom)
        .join(InventoryRoom, InventoryRoom.inventory_id == Inventory.id)
        .where(InventoryRoom.id == room_id)
        .options(joinedload(InventoryRoom.items))
    )
    row = db.execute(statement).unique().one_or_none()
    if row is None:
        return None
    inventory, contract_status, role, room = row
    return InventoryView(inventory, contract_status, role), room


def get_accessible_item(
    db: Session, contract_id: UUID, actor_id: UUID, item_id: UUID,
) -> tuple[InventoryView, InventoryItem] | None:
    statement = (
        _access_query(contract_id, actor_id)
        .add_columns(InventoryItem)
        .join(InventoryItem, InventoryItem.inventory_id == Inventory.id)
        .where(InventoryItem.id == item_id)
    )
    row = db.execute(statement).one_or_none()
    if row is None:
        return None
    inventory, contract_status, role, item = row
    return InventoryView(inventory, contract_status, role), item


def get_inventory_for_contract(
    db: Session, contract_id: UUID, *, lock: bool = False,
) -> Inventory:
    """Вызывать после проверки доступа; при записи уже держать lock договора."""
    statement = select(Inventory).where(Inventory.contract_id == contract_id)
    if lock:
        statement = statement.with_for_update(of=Inventory)
    inventory = db.scalar(statement.execution_options(populate_existing=True))
    if inventory is None:
        raise NotFoundError("Опись не найдена")
    return inventory


def get_room_for_inventory(
    db: Session, inventory_id: UUID, room_id: UUID, *, lock: bool = False,
) -> InventoryRoom:
    statement = select(InventoryRoom).where(
        InventoryRoom.inventory_id == inventory_id, InventoryRoom.id == room_id,
    )
    if lock:
        statement = statement.with_for_update(of=InventoryRoom)
    room = db.scalar(statement.execution_options(populate_existing=True))
    if room is None:
        raise NotFoundError("Комната не найдена")
    return room


def get_item_for_inventory(
    db: Session, inventory_id: UUID, item_id: UUID, *, lock: bool = False,
) -> InventoryItem:
    statement = select(InventoryItem).where(
        InventoryItem.inventory_id == inventory_id, InventoryItem.id == item_id,
    )
    if lock:
        statement = statement.with_for_update(of=InventoryItem)
    item = db.scalar(statement.execution_options(populate_existing=True))
    if item is None:
        raise NotFoundError("Предмет не найден")
    return item


def list_rooms(db: Session, inventory_id: UUID, *, lock: bool = False) -> list[InventoryRoom]:
    statement = (
        select(InventoryRoom).where(InventoryRoom.inventory_id == inventory_id)
        .order_by(InventoryRoom.sort_order, InventoryRoom.id)
    )
    if lock:
        statement = statement.with_for_update(of=InventoryRoom)
    return list(db.scalars(statement.execution_options(populate_existing=True)))


def list_room_items(
    db: Session, inventory_id: UUID, room_id: UUID, *, lock: bool = False,
) -> list[InventoryItem]:
    statement = (
        select(InventoryItem).where(
            InventoryItem.inventory_id == inventory_id, InventoryItem.room_id == room_id,
        )
        .order_by(InventoryItem.sort_order, InventoryItem.id)
    )
    if lock:
        statement = statement.with_for_update(of=InventoryItem)
    return list(db.scalars(statement.execution_options(populate_existing=True)))
