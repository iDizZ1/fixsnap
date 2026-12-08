from datetime import UTC, date, datetime
from uuid import uuid4

import pytest
from sqlalchemy import event

from app.core.exceptions import (
    BusinessValidationError,
    InvalidStateError,
    NotFoundError,
    PermissionDeniedError,
)
from app.modules.contracts import service
from app.modules.contracts.enums import ContractRole, ContractStatus
from app.modules.contracts.models import Contract, ContractParticipant
from app.modules.contracts.permissions import ContractPermission
from app.modules.contracts.schemas import ContractCreate, ContractDisplayStatus, ContractUpdate
from app.modules.inventory.enums import InventoryStatus
from app.modules.inventory.models import Inventory
from tests.contracts.helpers import contract_counts, make_contract, make_property, make_user


def test_create_contract_creates_owner_and_empty_inventory(db_session):
    owner = make_user(db_session, "+79990000211")
    property_ = make_property(db_session, owner)
    previous = make_contract(db_session, property_, owner, status=ContractStatus.ACTIVE)
    db_session.commit()
    previous_inventory_id = previous.inventory.id
    result = service.create_contract_draft(
        db_session, owner, property_.id,
        ContractCreate(starts_on="2026-12-10", ends_on="2027-12-10", deposit_minor=3000000),
    )
    assert result.contract.lifecycle_status == ContractStatus.DRAFT
    assert result.contract.my_role == ContractRole.OWNER
    assert result.contract.deposit_minor == 3000000
    assert result.contract.property_id == property_.id
    assert result.contract.inventory_status == InventoryStatus.DRAFT
    assert result.contract.inventory_revision == result.inventory_revision == 1
    assert result.inventory_id != previous_inventory_id
    assert len(result.contract.participants) == 1
    assert result.contract.participants[0].user_id == owner.id
    assert contract_counts(db_session) == (2, 2, 2)
    assert previous.lifecycle_status == ContractStatus.ACTIVE


def test_manager_can_create_without_existing_membership(db_session, contract_scenario):
    s = contract_scenario
    result = service.create_contract_draft(
        db_session, s.manager_only, s.foreign.property_id, ContractCreate(),
    )
    assert result.contract.my_role == ContractRole.OWNER
    assert result.contract.participants[0].user_id == s.manager_only.id


def test_create_checks_property_access_before_lock(db_session, contract_scenario, monkeypatch):
    s = contract_scenario

    def forbidden_lock(*args, **kwargs):
        pytest.fail("Запрещённый запрос попытался заблокировать квартиру")

    monkeypatch.setattr(service.property_repository, "get_managed_property", forbidden_lock)
    before = contract_counts(db_session)
    with pytest.raises(PermissionDeniedError):
        service.create_contract_draft(db_session, s.tenant, s.property.id, ContractCreate())
    for property_id in (s.property.id, uuid4()):
        with pytest.raises(NotFoundError):
            service.create_contract_draft(db_session, s.outsider, property_id, ContractCreate())
    assert contract_counts(db_session) == before


def test_inactive_manager_cannot_create(db_session):
    owner = make_user(db_session, "+79990000212")
    property_ = make_property(db_session, owner)
    owner.deactivated_at = datetime.now(UTC)
    db_session.commit()
    with pytest.raises(NotFoundError):
        service.create_contract_draft(db_session, owner, property_.id, ContractCreate())
    assert contract_counts(db_session) == (0, 0, 0)


@pytest.mark.parametrize("model", [Contract, ContractParticipant, Inventory])
def test_creation_rolls_back_all_rows_on_insert_failure(db_session, model):
    owner = make_user(db_session, "+79990000213")
    property_ = make_property(db_session, owner)
    db_session.commit()

    def fail_insert(*args):
        raise RuntimeError("Искусственный сбой записи")

    event.listen(model, "before_insert", fail_insert)
    try:
        with pytest.raises(RuntimeError, match="Искусственный сбой"):
            service.create_contract_draft(db_session, owner, property_.id, ContractCreate())
    finally:
        event.remove(model, "before_insert", fail_insert)
    assert contract_counts(db_session) == (0, 0, 0)


def test_read_and_filter_contracts_use_membership_not_property_management(
    db_session, contract_scenario,
):
    s = contract_scenario
    result = service.list_my_contracts(db_session, s.owner, role=ContractRole.TENANT)
    assert result.total == 1 and result.items[0].id == s.reversed_roles.id
    assert result.items[0].my_role == ContractRole.TENANT
    assert result.items[0].property.can_edit is True
    assert ContractPermission.UPDATE_CONTRACT_TERMS not in result.items[0].allowed_actions
    detail = service.get_contract(db_session, s.tenant, s.draft.id)
    assert detail.my_role == ContractRole.TENANT and not detail.property.can_edit
    assert ContractPermission.READ_CONTRACT in detail.allowed_actions
    assert ContractPermission.READ_INVENTORY not in detail.allowed_actions
    assert detail.inventory_revision == 1
    assert len(detail.participants) == 2
    for participant in detail.participants:
        assert set(participant.model_dump()) == {"user_id", "role", "full_name", "joined_at"}
    for actor, contract_id in [(s.outsider, s.draft.id), (s.manager_only, s.foreign.id)]:
        with pytest.raises(NotFoundError):
            service.get_contract(db_session, actor, contract_id)


def test_update_merges_dates_and_distinguishes_null(db_session, contract_scenario):
    s = contract_scenario
    updated = service.update_contract_terms(
        db_session, s.owner, s.draft.id,
        ContractUpdate(starts_on="2026-12-10", ends_on="2027-12-10", deposit_minor=3000000),
    )
    assert updated.starts_on == date(2026, 12, 10)
    assert updated.ends_on == date(2027, 12, 10)
    before = updated.model_dump()
    with pytest.raises(BusinessValidationError):
        service.update_contract_terms(
            db_session, s.owner, s.draft.id, ContractUpdate(starts_on="2027-12-11"),
        )
    with pytest.raises(BusinessValidationError):
        service.update_contract_terms(
            db_session, s.owner, s.draft.id, ContractUpdate(ends_on="2026-12-10"),
        )
    assert service.get_contract(db_session, s.owner, s.draft.id).model_dump() == before
    updated = service.update_contract_terms(
        db_session, s.owner, s.draft.id, ContractUpdate(starts_on=None, deposit_minor=0),
    )
    assert updated.starts_on is None and updated.ends_on == date(2027, 12, 10)
    assert updated.deposit_minor == 0
    updated = service.update_contract_terms(
        db_session, s.owner, s.draft.id, ContractUpdate(deposit_minor=None),
    )
    assert updated.deposit_minor is None
    assert updated.inventory_revision == 1
    assert service.update_contract_terms(
        db_session, s.owner, s.draft.id, ContractUpdate(),
    ) == updated


@pytest.mark.parametrize("status", [
    ContractStatus.ACTIVE, ContractStatus.CHECKOUT, ContractStatus.ARCHIVED,
    ContractStatus.CANCELLED,
])
def test_terms_cannot_be_updated_outside_draft(db_session, status):
    owner = make_user(db_session, "+79990000214")
    property_ = make_property(db_session, owner)
    contract = make_contract(db_session, property_, owner, status=status)
    db_session.commit()
    with pytest.raises(InvalidStateError):
        service.update_contract_terms(
            db_session, owner, contract.id, ContractUpdate(deposit_minor=1),
        )
    assert service.get_contract(db_session, owner, contract.id).deposit_minor is None


@pytest.mark.parametrize("inventory_status", [InventoryStatus.IN_REVIEW, InventoryStatus.LOCKED])
def test_terms_frozen_when_inventory_is_not_editable(
    db_session, contract_scenario, inventory_status,
):
    s = contract_scenario
    s.draft.inventory.status = inventory_status
    if inventory_status == InventoryStatus.LOCKED:
        s.draft.inventory.locked_at = datetime.now(UTC)
    db_session.commit()
    before = service.get_contract(db_session, s.owner, s.draft.id)
    assert before.display_status == ContractDisplayStatus.UNDER_REVIEW
    assert ContractPermission.UPDATE_CONTRACT_TERMS not in before.allowed_actions
    with pytest.raises(InvalidStateError):
        service.update_contract_terms(
            db_session, s.owner, s.draft.id, ContractUpdate(deposit_minor=1),
        )
    assert service.get_contract(db_session, s.owner, s.draft.id) == before


def test_update_rejects_tenant_and_outsider_before_lock(db_session, contract_scenario, monkeypatch):
    s = contract_scenario

    def forbidden_lock(*args):
        pytest.fail("Запрещённый запрос попытался заблокировать договор")

    monkeypatch.setattr(service.repository, "lock_contract", forbidden_lock)
    with pytest.raises(PermissionDeniedError):
        service.update_contract_terms(db_session, s.tenant, s.draft.id, ContractUpdate())
    with pytest.raises(NotFoundError):
        service.update_contract_terms(db_session, s.outsider, s.draft.id, ContractUpdate())


def test_update_rechecks_state_under_lock(db_session, contract_scenario, monkeypatch):
    s = contract_scenario
    original_lock = service.repository.lock_contract

    def change_state(db, contract_id):
        contract = original_lock(db, contract_id)
        contract.lifecycle_status = ContractStatus.CANCELLED
        db.flush()
        return contract

    monkeypatch.setattr(service.repository, "lock_contract", change_state)
    with pytest.raises(InvalidStateError):
        service.update_contract_terms(
            db_session, s.owner, s.draft.id, ContractUpdate(deposit_minor=1),
        )
    detail = service.get_contract(db_session, s.owner, s.draft.id)
    assert detail.deposit_minor is None and detail.lifecycle_status == ContractStatus.DRAFT
