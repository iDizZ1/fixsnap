from datetime import UTC, datetime
from decimal import Decimal
from uuid import UUID

from sqlalchemy.orm import Session

from app.modules.contracts.enums import ContractRole
from app.modules.contracts.models import Contract, ContractParticipant
from app.modules.properties.models import Property
from app.modules.users.models import User


def make_user(db: Session, phone: str) -> User:
    # Условные номера +7, без вызова провайдера доставки.
    user = User(phone_e164=phone, phone_verified_at=datetime.now(UTC))
    db.add(user)
    db.flush()
    return user


def make_property(db: Session, manager: User, address: str) -> Property:
    property_ = Property(
        manager=manager, city="Москва", address_line=address, timezone="Europe/Moscow",
        area_m2=Decimal("45.50"), residential_room_count=2,
    )
    db.add(property_)
    db.flush()
    return property_


def add_contract(
    db: Session, property_: Property, owner: User, tenant: User | None = None,
) -> Contract:
    contract = Contract(property=property_, created_by=owner)
    db.add(ContractParticipant(contract=contract, user=owner, role=ContractRole.OWNER))
    if tenant is not None:
        db.add(ContractParticipant(contract=contract, user=tenant, role=ContractRole.TENANT))
    db.flush()
    return contract


def property_ids(items: list[Property]) -> set[UUID]:
    return {item.id for item in items}
