from dataclasses import dataclass
from datetime import UTC, datetime

from sqlalchemy.orm import Session

from app.modules.contracts.enums import ContractRole, ContractStatus
from app.modules.contracts.models import Contract, ContractParticipant
from app.modules.inventory.enums import InventoryStatus
from app.modules.inventory.models import Inventory, InventoryItem, InventoryRoom
from app.modules.properties.models import Property
from app.modules.users.models import User


def make_user(db: Session, phone: str) -> User:
    user = User(phone_e164=phone, phone_verified_at=datetime.now(UTC))
    db.add(user)
    db.flush()
    return user


def make_contract(
    db: Session, property_: Property, owner: User, *, tenant: User | None = None,
    status: ContractStatus = ContractStatus.DRAFT,
    inventory_status: InventoryStatus = InventoryStatus.DRAFT,
) -> Contract:
    contract = Contract(property=property_, created_by=owner, lifecycle_status=status)
    if status == ContractStatus.ARCHIVED:
        contract.archived_at = datetime.now(UTC)
    inventory = Inventory(contract=contract, status=inventory_status, revision=1)
    if inventory_status == InventoryStatus.LOCKED:
        inventory.locked_at = datetime.now(UTC)
    db.add_all([
        contract, inventory,
        ContractParticipant(contract=contract, user=owner, role=ContractRole.OWNER),
    ])
    if tenant is not None:
        db.add(ContractParticipant(contract=contract, user=tenant, role=ContractRole.TENANT))
    db.flush()
    return contract


def make_room(
    db: Session, inventory: Inventory, actor: User, name: str = "Кухня", *, sort_order: int = 0,
) -> InventoryRoom:
    room = InventoryRoom(
        inventory_id=inventory.id, created_by_user_id=actor.id, name=name, sort_order=sort_order,
    )
    db.add(room)
    db.flush()
    return room


def make_item(
    db: Session, room: InventoryRoom, actor: User, name: str = "Стол", *, sort_order: int = 0,
) -> InventoryItem:
    item = InventoryItem(
        inventory_id=room.inventory_id, room_id=room.id, created_by_user_id=actor.id,
        name=name, sort_order=sort_order,
    )
    db.add(item)
    db.flush()
    return item


@dataclass(frozen=True)
class InventoryScenario:
    owner: User
    tenant: User
    outsider: User
    property: Property
    contract: Contract
    inventory: Inventory
    room: InventoryRoom
    item: InventoryItem
    other_room: InventoryRoom
    other_item: InventoryItem
    foreign_contract: Contract
    foreign_room: InventoryRoom
    foreign_item: InventoryItem


def make_scenario(db: Session) -> InventoryScenario:
    owner = make_user(db, "+79990000401")
    tenant = make_user(db, "+79990000402")
    outsider = make_user(db, "+79990000403")
    property_ = Property(
        manager=owner, city="Москва", address_line="Тестовая, 1", timezone="Europe/Moscow",
    )
    db.add(property_)
    db.flush()
    contract = make_contract(db, property_, owner, tenant=tenant)
    inventory = contract.inventory
    room = make_room(db, inventory, owner)
    item = make_item(db, room, owner)
    other_room = make_room(db, inventory, owner, "Спальня", sort_order=1)
    other_item = make_item(db, other_room, owner, "Шкаф")
    # Чужой договор относится к той же квартире: управляющий не наследует права.
    foreign_contract = make_contract(db, property_, outsider)
    foreign_room = make_room(db, foreign_contract.inventory, outsider)
    foreign_item = make_item(db, foreign_room, outsider)
    return InventoryScenario(
        owner, tenant, outsider, property_, contract, inventory, room, item,
        other_room, other_item, foreign_contract, foreign_room, foreign_item,
    )
