from datetime import UTC, datetime
from unittest.mock import Mock
from uuid import uuid4

import pytest
from sqlalchemy.dialects import postgresql

from app.core.exceptions import (
    InvalidStateError,
    NotFoundError,
    PermissionDeniedError,
    RevisionConflictError,
)
from app.modules.auth.errors import AuthError
from app.modules.contracts.enums import ContractStatus
from app.modules.inventory import revisions
from app.modules.inventory.enums import InventoryStatus
from app.modules.inventory.models import Inventory
from app.modules.inventory.schemas import MAX_REVISION


def test_revision_primitives():
    inventory = Inventory(revision=7)
    revisions.check_inventory_revision(inventory, 7)
    with pytest.raises(RevisionConflictError) as caught:
        revisions.check_inventory_revision(inventory, 6)
    assert caught.value.details == {"current_revision": 7}
    assert inventory.revision == 7
    assert revisions.bump_inventory_revision(inventory) == 8
    inventory.revision = MAX_REVISION
    with pytest.raises(InvalidStateError):
        revisions.bump_inventory_revision(inventory)
    assert inventory.revision == MAX_REVISION


def test_lock_order_and_no_internal_commit(monkeypatch):
    db = Mock()
    contract_id, actor_id = uuid4(), uuid4()
    inventory = Inventory(revision=5)
    calls = Mock()
    calls.inventory.return_value = inventory
    monkeypatch.setattr(revisions, "require_inventory_editable", calls.permission)
    monkeypatch.setattr(revisions, "lock_contract", calls.contract)
    monkeypatch.setattr(revisions, "get_inventory_for_contract", calls.inventory)

    def active(statement):
        calls.active()
        sql = str(statement.compile(dialect=postgresql.dialect()))
        assert "FOR SHARE OF users" in sql and "deactivated_at IS NULL" in sql
        return actor_id

    db.scalar.side_effect = active
    assert revisions.lock_inventory_for_edit(db, contract_id, actor_id, 5) is inventory
    assert [call[0] for call in calls.mock_calls] == [
        "permission", "contract", "inventory", "permission", "active",
    ]
    calls.inventory.assert_called_once_with(db, contract_id, lock=True)
    db.commit.assert_not_called()
    db.rollback.assert_not_called()


def test_failed_precheck_does_not_lock_foreign_contract(monkeypatch):
    db = Mock()
    permission = Mock(side_effect=NotFoundError("Договор не найден"))
    lock = Mock()
    monkeypatch.setattr(revisions, "require_inventory_editable", permission)
    monkeypatch.setattr(revisions, "lock_contract", lock)
    with pytest.raises(NotFoundError):
        revisions.lock_inventory_for_edit(db, uuid4(), uuid4(), 1)
    lock.assert_not_called()
    db.scalar.assert_not_called()


def test_second_permission_check_rejects_state_change(monkeypatch):
    db = Mock()
    monkeypatch.setattr(revisions, "require_inventory_editable", Mock(
        side_effect=[None, InvalidStateError()],
    ))
    monkeypatch.setattr(revisions, "lock_contract", Mock())
    monkeypatch.setattr(revisions, "get_inventory_for_contract", Mock())
    with pytest.raises(InvalidStateError):
        revisions.lock_inventory_for_edit(db, uuid4(), uuid4(), 1)
    db.scalar.assert_not_called()


def test_deactivation_between_checks_is_rejected(monkeypatch):
    db = Mock()
    db.scalar.return_value = None
    monkeypatch.setattr(revisions, "require_inventory_editable", Mock())
    monkeypatch.setattr(revisions, "lock_contract", Mock())
    monkeypatch.setattr(revisions, "get_inventory_for_contract", Mock())
    with pytest.raises(AuthError) as error:
        revisions.lock_inventory_for_edit(db, uuid4(), uuid4(), 1)
    assert error.value.code == "UNAUTHORIZED"


def test_lock_fresh_inventory_and_rollback(db_session, inventory_scenario):
    s = inventory_scenario
    inventory = revisions.lock_inventory_for_edit(db_session, s.contract.id, s.owner.id, 1)
    revisions.bump_inventory_revision(inventory)
    db_session.flush()
    assert inventory.revision == 2
    db_session.rollback()
    assert s.inventory.revision == 1


@pytest.mark.parametrize("actor,contract,expected,error", [
    ("tenant", "contract", 1, PermissionDeniedError),
    ("outsider", "contract", 1, NotFoundError),
    ("owner", "foreign_contract", 1, NotFoundError),
    ("owner", "contract", 2, RevisionConflictError),
])
def test_access_and_revision_errors(
    db_session, inventory_scenario, actor, contract, expected, error,
):
    s = inventory_scenario
    with pytest.raises(error):
        revisions.lock_inventory_for_edit(db_session, getattr(s, contract).id,
                                          getattr(s, actor).id, expected)
    db_session.rollback()
    assert s.inventory.revision == 1


@pytest.mark.parametrize("status", [InventoryStatus.IN_REVIEW, InventoryStatus.LOCKED])
def test_cannot_lock_non_draft_inventory(db_session, inventory_scenario, status):
    s = inventory_scenario
    s.inventory.status = status
    if status == InventoryStatus.LOCKED:
        s.inventory.locked_at = datetime.now(UTC)
    db_session.commit()
    with pytest.raises(InvalidStateError):
        revisions.lock_inventory_for_edit(db_session, s.contract.id, s.owner.id, 1)


@pytest.mark.parametrize("status", [ContractStatus.ACTIVE, ContractStatus.CANCELLED])
def test_cannot_edit_non_draft_contract(db_session, inventory_scenario, status):
    s = inventory_scenario
    s.contract.lifecycle_status = status
    db_session.commit()
    with pytest.raises(InvalidStateError):
        revisions.lock_inventory_for_edit(db_session, s.contract.id, s.owner.id, 1)
