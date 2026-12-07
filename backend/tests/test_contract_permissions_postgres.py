from datetime import UTC, datetime
from uuid import uuid4

import pytest
from sqlalchemy.orm import Session

from app.core.exceptions import InvalidStateError, NotFoundError, PermissionDeniedError
from app.modules.contracts.enums import ContractRole, ContractStatus
from app.modules.contracts.models import Contract, ContractParticipant
from app.modules.contracts.permissions import (
    ContractPermission,
    get_allowed_actions,
    get_contract_participant,
    require_contract_member,
    require_contract_permission,
    require_contract_role,
    require_inventory_editable,
)
from app.modules.inventory.enums import InventoryStatus
from app.modules.inventory.models import Inventory
from app.modules.properties.models import Property
from app.modules.users.models import User


@pytest.fixture
def contract_members(db_session: Session):
    now = datetime.now(UTC)
    owner, tenant, outsider = [
        User(phone_e164=phone, phone_verified_at=now)
        for phone in (
            "+79990000001",
            "+79990000002",
            "+79990000003",
        )
    ]

    property_ = Property(
        manager=outsider,
        city="Москва",
        address_line="Тестовая, 1",
        timezone="Europe/Moscow",
    )

    contract = Contract(property=property_, created_by=outsider)
    another = Contract(property=property_, created_by=tenant)

    db_session.add_all([
        owner, tenant, outsider, property_, contract, another,
        ContractParticipant(contract=contract, user=owner, role=ContractRole.OWNER),
        ContractParticipant(contract=contract, user=tenant, role=ContractRole.TENANT),
        ContractParticipant(contract=another, user=tenant, role=ContractRole.OWNER),
        ContractParticipant(contract=another, user=owner, role=ContractRole.TENANT),
    ])

    db_session.flush()
    return owner, tenant, outsider, contract, another


def test_roles_are_scoped_to_contract(db_session: Session, contract_members) -> None:
    owner, tenant, _, contract, another = contract_members
    assert require_contract_role(db_session, contract.id, owner.id, ContractRole.OWNER)
    assert require_contract_role(db_session, another.id, owner.id, ContractRole.TENANT)
    assert require_contract_role(db_session, another.id, tenant.id, ContractRole.OWNER)
    with pytest.raises(PermissionDeniedError):
        require_contract_role(db_session, contract.id, tenant.id, ContractRole.OWNER)


def test_manager_and_creator_without_membership_cannot_read(
    db_session: Session, contract_members,
) -> None:
    _, _, outsider, contract, _ = contract_members
    assert get_contract_participant(db_session, contract.id, outsider.id) is None
    for contract_id in (contract.id, uuid4()):
        with pytest.raises(NotFoundError, match="Договор не найден"):
            require_contract_member(db_session, contract_id, outsider.id)


def test_inactive_member_cannot_access(db_session: Session, contract_members) -> None:
    owner, _, _, contract, _ = contract_members
    owner.deactivated_at = datetime.now(UTC)
    db_session.flush()
    with pytest.raises(NotFoundError):
        require_contract_role(db_session, contract.id, owner.id, ContractRole.OWNER)


def test_inventory_visibility_and_contract_scope(db_session: Session, contract_members) -> None:
    owner, tenant, outsider, contract, another = contract_members
    inventory = Inventory(contract=contract)
    db_session.add(inventory)
    db_session.flush()
    assert require_inventory_editable(db_session, contract.id, owner.id)
    assert require_contract_permission(
        db_session, contract.id, tenant.id, ContractPermission.READ_CONTRACT,
    )
    with pytest.raises(PermissionDeniedError):
        require_contract_permission(
            db_session, contract.id, tenant.id, ContractPermission.READ_INVENTORY,
        )
    with pytest.raises(NotFoundError):
        require_contract_permission(
            db_session, contract.id, outsider.id, ContractPermission.READ_INVENTORY,
        )
    with pytest.raises(NotFoundError):
        require_contract_permission(
            db_session, another.id, tenant.id, ContractPermission.READ_INVENTORY,
        )
    inventory.status = InventoryStatus.IN_REVIEW
    db_session.flush()
    assert ContractPermission.READ_INVENTORY in get_allowed_actions(
        db_session, contract.id, tenant.id,
    )
    with pytest.raises(InvalidStateError):
        require_inventory_editable(db_session, contract.id, owner.id)
    inventory.status = InventoryStatus.LOCKED
    inventory.locked_at = datetime.now(UTC)
    contract.lifecycle_status = ContractStatus.ACTIVE
    db_session.flush()
    assert ContractPermission.READ_INVENTORY in get_allowed_actions(
        db_session, contract.id, tenant.id,
    )
    with pytest.raises(InvalidStateError):
        require_contract_permission(
            db_session, contract.id, owner.id, ContractPermission.CANCEL_CONTRACT,
        )
