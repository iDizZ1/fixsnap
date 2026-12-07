from dataclasses import dataclass
from datetime import UTC, date, datetime
from decimal import Decimal
from uuid import uuid4

import pytest
from sqlalchemy import select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.modules.contracts.enums import ContractRole, ContractStatus
from app.modules.contracts.models import Contract, ContractParticipant
from app.modules.inventory.enums import InventoryStatus, ItemCondition
from app.modules.inventory.models import Inventory, InventoryItem, InventoryRoom
from app.modules.properties.models import Property
from app.modules.users.models import User


@dataclass
class Rental:
    owner: User
    tenant: User
    property: Property
    contract: Contract
    inventory: Inventory
    room: InventoryRoom
    item: InventoryItem


def make_user(phone: str) -> User:
    return User(phone_e164=phone, phone_verified_at=datetime.now(UTC))


def make_property(manager: User) -> Property:
    return Property(
        manager=manager, city="Москва", address_line="Тестовая улица, 1",
        area_m2=Decimal("42.50"), residential_room_count=1, timezone="Europe/Moscow",
    )


def make_contract(property_: Property, owner: User) -> Contract:
    return Contract(property=property_, created_by=owner)


@pytest.fixture
def rental(db_session: Session) -> Rental:
    owner = make_user("+12025550101")
    tenant = make_user("+12025550102")
    property_ = make_property(owner)
    contract = make_contract(property_, owner)
    participants = [
        ContractParticipant(contract=contract, user=owner, role=ContractRole.OWNER),
        ContractParticipant(contract=contract, user=tenant, role=ContractRole.TENANT),
    ]
    inventory = Inventory(contract=contract)
    room = InventoryRoom(inventory=inventory, name="Кухня", created_by=owner)
    item = InventoryItem(room=room, name="Холодильник", created_by=owner)
    db_session.add_all([owner, tenant, property_, contract, *participants, inventory, room, item])
    db_session.flush()
    return Rental(owner, tenant, property_, contract, inventory, room, item)


def assert_constraint(error: pytest.ExceptionInfo[IntegrityError], name: str) -> None:
    assert error.value.orig.diag.constraint_name == name


def test_contract_tree(db_session: Session, rental: Rental) -> None:
    db_session.expire_all()
    contract = db_session.get(Contract, rental.contract.id)
    assert contract.property.manager.id == rental.owner.id
    assert contract.lifecycle_status == ContractStatus.DRAFT
    assert contract.starts_on is None and contract.ends_on is None
    assert contract.deposit_minor is None and contract.currency == "RUB"
    assert {participant.role for participant in contract.participants} == set(ContractRole)
    assert contract.inventory.status == InventoryStatus.DRAFT
    assert contract.inventory.revision == 1
    item = contract.inventory.rooms[0].items[0]
    assert item.inventory_id == contract.inventory.id
    assert item.room_id == rental.room.id
    assert item.condition is None
    assert item.inventory.id == contract.inventory.id
    assert contract.inventory.items[0].id == item.id
    assert item.created_at.tzinfo is not None
    assert item.updated_at.tzinfo is not None


def test_different_roles_in_different_contracts(db_session: Session, rental: Rental) -> None:
    another_property = make_property(rental.tenant)
    another_contract = make_contract(another_property, rental.tenant)
    db_session.add_all([
        another_property, another_contract,
        ContractParticipant(
            contract=another_contract, user=rental.tenant, role=ContractRole.OWNER,
        ),
        ContractParticipant(
            contract=another_contract, user=rental.owner, role=ContractRole.TENANT,
        ),
    ])
    db_session.flush()
    roles = db_session.scalars(
        select(ContractParticipant.role).where(ContractParticipant.user_id == rental.owner.id)
    ).all()
    assert set(roles) == {ContractRole.OWNER, ContractRole.TENANT}


def test_separate_inventory_for_new_contract(db_session: Session, rental: Rental) -> None:
    rental.item.condition = ItemCondition.GOOD
    another_contract = make_contract(rental.property, rental.owner)
    inventory = Inventory(contract=another_contract)
    room = InventoryRoom(inventory=inventory, name="Кухня", created_by=rental.owner)
    item = InventoryItem(
        room=room, name="Холодильник", created_by=rental.owner, condition=ItemCondition.DAMAGED,
    )
    db_session.add_all([another_contract, inventory, room, item])
    db_session.flush()
    db_session.expire_all()
    assert rental.item.condition == ItemCondition.GOOD
    assert item.condition == ItemCondition.DAMAGED
    assert rental.item.id != item.id
    assert rental.inventory.id != inventory.id
    assert len(rental.property.contracts) == 2


def test_duplicate_phone(db_session: Session, rental: Rental) -> None:
    db_session.add(make_user(rental.owner.phone_e164))
    with pytest.raises(IntegrityError) as error:
        db_session.flush()
    assert_constraint(error, "uq_users_phone_e164")


def test_invalid_phone(db_session: Session) -> None:
    db_session.add(make_user("not-a-phone"))
    with pytest.raises(IntegrityError) as error:
        db_session.flush()
    assert_constraint(error, "ck_users_phone_format")


@pytest.mark.parametrize(("field", "value", "constraint"), [
    ("area_m2", Decimal("-1"), "ck_properties_positive_area"),
    ("residential_room_count", -1, "ck_properties_nonnegative_room_count"),
    ("city", "   ", "ck_properties_city_not_blank"),
    ("address_line", "", "ck_properties_address_not_blank"),
])
def test_property_constraints(
    db_session: Session, rental: Rental, field: str, value, constraint: str,
) -> None:
    setattr(rental.property, field, value)
    with pytest.raises(IntegrityError) as error:
        db_session.flush()
    assert_constraint(error, constraint)


def test_contract_dates(db_session: Session, rental: Rental) -> None:
    rental.contract.starts_on = date(2026, 12, 10)
    rental.contract.ends_on = date(2026, 12, 9)
    with pytest.raises(IntegrityError) as error:
        db_session.flush()
    assert_constraint(error, "ck_contracts_date_order")


def test_negative_deposit(db_session: Session, rental: Rental) -> None:
    rental.contract.deposit_minor = -1
    with pytest.raises(IntegrityError) as error:
        db_session.flush()
    assert_constraint(error, "ck_contracts_nonnegative_deposit")


def test_currency(db_session: Session, rental: Rental) -> None:
    rental.contract.currency = "EUR"
    with pytest.raises(IntegrityError) as error:
        db_session.flush()
    assert_constraint(error, "ck_contracts_currency_rub")


def test_archive_timestamp(db_session: Session, rental: Rental) -> None:
    rental.contract.lifecycle_status = ContractStatus.ARCHIVED
    with pytest.raises(IntegrityError) as error:
        db_session.flush()
    assert_constraint(error, "ck_contracts_archive_timestamp")


def test_duplicate_participant(db_session: Session, rental: Rental) -> None:
    contract = make_contract(rental.property, rental.owner)
    db_session.add(ContractParticipant(
        contract=contract, user=rental.owner, role=ContractRole.OWNER,
    ))
    db_session.flush()
    db_session.add(ContractParticipant(
        contract=contract, user=rental.owner, role=ContractRole.TENANT,
    ))
    with pytest.raises(IntegrityError) as error:
        db_session.flush()
    assert_constraint(error, "uq_contract_participants_contract_id_user_id")


def test_duplicate_role(db_session: Session, rental: Rental) -> None:
    third_user = make_user("+12025550103")
    db_session.add(ContractParticipant(
        contract=rental.contract, user=third_user, role=ContractRole.TENANT,
    ))
    with pytest.raises(IntegrityError) as error:
        db_session.flush()
    assert_constraint(error, "uq_contract_participants_contract_id_role")


def test_invalid_role_in_database(db_session: Session, rental: Rental) -> None:
    # Проверяем именно ограничение PostgreSQL, а не валидацию ORM.
    with pytest.raises(IntegrityError) as error:
        db_session.execute(text("""
            UPDATE contract_participants SET role = 'ADMIN'
            WHERE contract_id = :contract_id AND user_id = :user_id
        """), {"contract_id": rental.contract.id, "user_id": rental.owner.id})
    assert_constraint(error, "ck_contract_participants_role")


def test_one_active_contract(db_session: Session, rental: Rental) -> None:
    rental.contract.lifecycle_status = ContractStatus.ACTIVE
    second_contract = make_contract(rental.property, rental.owner)
    db_session.add(second_contract)
    db_session.flush()
    assert second_contract.lifecycle_status == ContractStatus.DRAFT
    second_contract.lifecycle_status = ContractStatus.CHECKOUT
    with pytest.raises(IntegrityError) as error:
        db_session.flush()
    assert_constraint(error, "uq_properties_current_contract")


def test_one_inventory_per_contract(db_session: Session, rental: Rental) -> None:
    db_session.add(Inventory(contract_id=rental.contract.id))
    with pytest.raises(IntegrityError) as error:
        db_session.flush()
    assert_constraint(error, "uq_inventories_contract_id")


def test_cross_inventory_room_rejected(db_session: Session, rental: Rental) -> None:
    contract = make_contract(rental.property, rental.owner)
    inventory = Inventory(contract=contract)
    db_session.add_all([contract, inventory])
    db_session.flush()
    # Обе ссылки по отдельности существуют, но комната относится к другой описи.
    db_session.add(InventoryItem(
        inventory_id=inventory.id, room_id=rental.room.id,
        name="Чужой предмет", created_by_user_id=rental.owner.id,
    ))
    with pytest.raises(IntegrityError) as error:
        db_session.flush()
    assert_constraint(error, "fk_inventory_items_room_id_inventory_id_inventory_rooms")


def test_missing_foreign_key(db_session: Session, rental: Rental) -> None:
    db_session.add(InventoryRoom(
        inventory_id=uuid4(), name="Комната", created_by_user_id=rental.owner.id,
    ))
    with pytest.raises(IntegrityError) as error:
        db_session.flush()
    assert_constraint(error, "fk_inventory_rooms_inventory_id_inventories")


def test_inventory_revision(db_session: Session, rental: Rental) -> None:
    rental.inventory.revision = 0
    with pytest.raises(IntegrityError) as error:
        db_session.flush()
    assert_constraint(error, "ck_inventories_positive_revision")


def test_lock_timestamp(db_session: Session, rental: Rental) -> None:
    rental.inventory.status = InventoryStatus.LOCKED
    with pytest.raises(IntegrityError) as error:
        db_session.flush()
    assert_constraint(error, "ck_inventories_lock_timestamp")


def test_room_sort_order(db_session: Session, rental: Rental) -> None:
    rental.room.sort_order = -1
    with pytest.raises(IntegrityError) as error:
        db_session.flush()
    assert_constraint(error, "ck_inventory_rooms_nonnegative_sort_order")


def test_item_sort_order(db_session: Session, rental: Rental) -> None:
    rental.item.sort_order = -1
    with pytest.raises(IntegrityError) as error:
        db_session.flush()
    assert_constraint(error, "ck_inventory_items_nonnegative_sort_order")


def test_invalid_condition_in_database(db_session: Session, rental: Rental) -> None:
    with pytest.raises(IntegrityError) as error:
        db_session.execute(text("""
            UPDATE inventory_items SET condition = 'UNKNOWN' WHERE id = :id
        """), {"id": rental.item.id})
    assert_constraint(error, "ck_inventory_items_condition")


def test_parent_deletion_is_restricted(db_session: Session, rental: Rental) -> None:
    db_session.delete(rental.room)
    with pytest.raises(IntegrityError) as error:
        db_session.flush()
    assert_constraint(error, "fk_inventory_items_room_id_inventory_id_inventory_rooms")
