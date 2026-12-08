from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.modules.contracts.enums import ContractRole, ContractStatus
from app.modules.contracts.models import Contract, ContractParticipant
from app.modules.inventory.models import Inventory
from app.modules.properties.models import Property
from app.modules.users.models import User


def make_user(db: Session, phone: str, *, name: str | None = None) -> User:
    user = User(phone_e164=phone, phone_verified_at=datetime.now(UTC), full_name=name)
    db.add(user)
    db.flush()
    return user


def make_property(db: Session, manager: User, address: str = "Тестовая, 1") -> Property:
    property_ = Property(
        manager=manager, city="Москва", address_line=address, timezone="Europe/Moscow",
    )
    db.add(property_)
    db.flush()
    return property_


def make_contract(
    db: Session, property_: Property, owner: User, *, tenant: User | None = None,
    status: ContractStatus = ContractStatus.DRAFT,
) -> Contract:
    contract = Contract(property=property_, created_by=owner, lifecycle_status=status)
    if status == ContractStatus.ARCHIVED:
        contract.archived_at = datetime.now(UTC)
    db.add_all([
        contract, ContractParticipant(contract=contract, user=owner, role=ContractRole.OWNER),
        Inventory(contract=contract),
    ])
    if tenant is not None:
        db.add(ContractParticipant(contract=contract, user=tenant, role=ContractRole.TENANT))
    db.flush()
    return contract


def contract_counts(db: Session) -> tuple[int, int, int]:
    return tuple(
        db.scalar(select(func.count()).select_from(model)) or 0
        for model in (Contract, ContractParticipant, Inventory)
    )


def contract_ids(views) -> set[UUID]:
    return {view.contract.id for view in views}
