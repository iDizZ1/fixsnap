from datetime import UTC, datetime
from uuid import uuid4

import pytest
from sqlalchemy import event

from app.core.exceptions import NotFoundError, PermissionDeniedError
from app.modules.contracts import service
from app.modules.contracts.enums import ContractRole, ContractStatus
from app.modules.contracts.models import Contract, ContractParticipant
from app.modules.contracts.schemas import ContractCreate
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
