from unittest.mock import Mock
from uuid import uuid4

import pytest
from sqlalchemy.orm import Session

from app.core.exceptions import InvalidStateError, NotFoundError, PermissionDeniedError
from app.db import models  # noqa: F401 - регистрация моделей
from app.modules.contracts.enums import ContractRole, ContractStatus
from app.modules.contracts.models import ContractParticipant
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


@pytest.mark.parametrize("role", list(ContractRole))
def test_member_and_role_return_participant(role: ContractRole) -> None:
    contract_id, actor_id = uuid4(), uuid4()
    participant = ContractParticipant(contract_id=contract_id, user_id=actor_id, role=role)
    db = Mock(spec=Session)
    db.scalar.return_value = participant
    assert get_contract_participant(db, contract_id, actor_id) is participant
    assert require_contract_member(db, contract_id, actor_id) is participant
    assert require_contract_role(db, contract_id, actor_id, role) is participant
    db.commit.assert_not_called()
    db.rollback.assert_not_called()


def test_missing_member_is_not_found() -> None:
    db = Mock(spec=Session)
    db.scalar.return_value = None
    contract_id, actor_id = uuid4(), uuid4()
    assert get_contract_participant(db, contract_id, actor_id) is None
    with pytest.raises(NotFoundError, match="Договор не найден"):
        require_contract_member(db, contract_id, actor_id)
    with pytest.raises(NotFoundError, match="Договор не найден"):
        require_contract_role(db, contract_id, actor_id, ContractRole.OWNER)
    db.commit.assert_not_called()
    db.rollback.assert_not_called()


def test_member_with_wrong_role_is_forbidden() -> None:
    db = Mock(spec=Session)
    db.scalar.return_value = ContractParticipant(role=ContractRole.TENANT)
    with pytest.raises(PermissionDeniedError):
        require_contract_role(db, uuid4(), uuid4(), ContractRole.OWNER)
    db.commit.assert_not_called()
    db.rollback.assert_not_called()


def _access_db(role, contract_status, inventory_status) -> Mock:
    db = Mock(spec=Session)
    participant = ContractParticipant(role=role)
    db.execute.return_value.one_or_none.return_value = (
        participant, contract_status, inventory_status,
    )
    return db


@pytest.mark.parametrize("status", list(ContractStatus))
@pytest.mark.parametrize("inventory_status", [None, *InventoryStatus])
@pytest.mark.parametrize("role", list(ContractRole))
def test_allowed_actions_match_policy(role, status, inventory_status) -> None:
    db = _access_db(role, status, inventory_status)
    contract_id, actor_id = uuid4(), uuid4()
    expected = {ContractPermission.READ_CONTRACT, ContractPermission.READ_PARTICIPANTS}
    if role == ContractRole.OWNER:
        expected.update({ContractPermission.LIST_INVITATIONS, ContractPermission.REVOKE_INVITATION})
        if status == ContractStatus.DRAFT:
            expected.update({
                ContractPermission.UPDATE_CONTRACT_TERMS,
                ContractPermission.CANCEL_CONTRACT,
                ContractPermission.CREATE_INVITATION,
                ContractPermission.REISSUE_INVITATION,
            })
            if inventory_status == InventoryStatus.DRAFT:
                expected.update({
                    ContractPermission.EDIT_INVENTORY,
                    ContractPermission.SUBMIT_INVENTORY_FOR_REVIEW,
                })
            elif inventory_status == InventoryStatus.IN_REVIEW:
                expected.update({
                    ContractPermission.RETURN_INVENTORY_TO_DRAFT,
                    ContractPermission.RESOLVE_REVIEW_DISPUTE,
                })
        if inventory_status is not None:
            expected.add(ContractPermission.READ_INVENTORY)
    elif inventory_status in {InventoryStatus.IN_REVIEW, InventoryStatus.LOCKED}:
        expected.add(ContractPermission.READ_INVENTORY)
        if status == ContractStatus.DRAFT and inventory_status == InventoryStatus.IN_REVIEW:
            expected.update({
                ContractPermission.CONFIRM_REVIEW_ITEM,
                ContractPermission.CONFIRM_REVIEW_ROOM,
                ContractPermission.DISPUTE_REVIEW_ITEM,
                ContractPermission.ADD_REVIEW_ITEM,
            })
    if status in {ContractStatus.ACTIVE, ContractStatus.CHECKOUT, ContractStatus.ARCHIVED}:
        expected.add(ContractPermission.READ_INSPECTIONS)
        expected.add(ContractPermission.READ_MAINTENANCE)
        if role == ContractRole.TENANT:
            expected.add(ContractPermission.CANCEL_MAINTENANCE_DRAFT)
    if status == ContractStatus.ACTIVE and inventory_status == InventoryStatus.LOCKED:
        expected.add(ContractPermission.CAPTURE_INSPECTIONS if role == ContractRole.TENANT
                     else ContractPermission.MANAGE_INSPECTIONS)
        expected.add(ContractPermission.UPDATE_MAINTENANCE)
        expected.add(ContractPermission.MANAGE_MAINTENANCE_DRAFT if role == ContractRole.TENANT
                     else ContractPermission.RESPOND_MAINTENANCE)
    assert set(get_allowed_actions(db, contract_id, actor_id)) == expected
    for action in ContractPermission:
        if action in expected:
            assert require_contract_permission(db, contract_id, actor_id, action).role == role
        else:
            with pytest.raises((NotFoundError, PermissionDeniedError, InvalidStateError)):
                require_contract_permission(db, contract_id, actor_id, action)
    db.commit.assert_not_called()
    db.rollback.assert_not_called()


@pytest.mark.parametrize(
    ("role", "status", "inventory", "action", "error"),
    [
        (ContractRole.TENANT, ContractStatus.ACTIVE, InventoryStatus.LOCKED,
         ContractPermission.UPDATE_CONTRACT_TERMS, PermissionDeniedError),
        (ContractRole.TENANT, ContractStatus.DRAFT, InventoryStatus.DRAFT,
         ContractPermission.READ_INVENTORY, PermissionDeniedError),
        (ContractRole.OWNER, ContractStatus.ACTIVE, InventoryStatus.DRAFT,
         ContractPermission.EDIT_INVENTORY, InvalidStateError),
        (ContractRole.OWNER, ContractStatus.DRAFT, InventoryStatus.IN_REVIEW,
         ContractPermission.EDIT_INVENTORY, InvalidStateError),
        (ContractRole.OWNER, ContractStatus.DRAFT, InventoryStatus.LOCKED,
         ContractPermission.EDIT_INVENTORY, InvalidStateError),
        (ContractRole.OWNER, ContractStatus.DRAFT, None,
         ContractPermission.READ_INVENTORY, NotFoundError),
    ],
)
def test_permission_error_priority(role, status, inventory, action, error) -> None:
    with pytest.raises(error):
        require_contract_permission(_access_db(role, status, inventory), uuid4(), uuid4(), action)


def test_missing_membership_denies_all_actions() -> None:
    db = Mock(spec=Session)
    db.execute.return_value.one_or_none.return_value = None
    with pytest.raises(NotFoundError, match="Договор не найден"):
        get_allowed_actions(db, uuid4(), uuid4())
    with pytest.raises(NotFoundError, match="Договор не найден"):
        require_contract_permission(db, uuid4(), uuid4(), ContractPermission.READ_CONTRACT)


def test_editable_inventory_helper() -> None:
    db = _access_db(ContractRole.OWNER, ContractStatus.DRAFT, InventoryStatus.DRAFT)
    assert require_inventory_editable(db, uuid4(), uuid4()).role == ContractRole.OWNER
    db = _access_db(ContractRole.OWNER, ContractStatus.DRAFT, InventoryStatus.LOCKED)
    with pytest.raises(InvalidStateError):
        require_inventory_editable(db, uuid4(), uuid4())


def test_unknown_action_is_denied() -> None:
    db = _access_db(ContractRole.OWNER, ContractStatus.DRAFT, InventoryStatus.DRAFT)
    with pytest.raises(PermissionDeniedError):
        require_contract_permission(db, uuid4(), uuid4(), "UNKNOWN_ACTION")


def test_access_query_is_scoped_and_joins_inventory() -> None:
    from sqlalchemy.dialects import postgresql

    db = _access_db(ContractRole.OWNER, ContractStatus.DRAFT, InventoryStatus.DRAFT)
    contract_id, actor_id = uuid4(), uuid4()
    get_allowed_actions(db, contract_id, actor_id)
    statement = db.execute.call_args.args[0]
    compiled = statement.compile(dialect=postgresql.dialect())
    sql = str(compiled)
    assert "JOIN users" in sql and "LEFT OUTER JOIN inventories" in sql
    assert "contract_participants.contract_id =" in sql
    assert "contract_participants.user_id =" in sql
    assert "users.deactivated_at IS NULL" in sql
    assert set(compiled.params.values()) == {contract_id, actor_id}
