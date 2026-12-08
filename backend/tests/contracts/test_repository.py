from datetime import UTC, datetime
from uuid import uuid4

import pytest

from app.core.exceptions import NotFoundError
from app.modules.contracts import repository
from app.modules.contracts.enums import ContractRole, ContractStatus
from tests.contracts.helpers import contract_ids


def test_contract_list_is_scoped_to_membership(db_session, contract_scenario):
    s = contract_scenario
    now = datetime.now(UTC)
    views, total = repository.list_accessible_contracts(db_session, s.owner.id, now=now)
    assert total == 3
    assert contract_ids(views) == {s.draft.id, s.archived.id, s.reversed_roles.id}
    assert {view.my_role for view in views} == set(ContractRole)
    views, total = repository.list_accessible_contracts(db_session, s.manager_only.id, now=now)
    assert not views and total == 0


def test_role_status_and_property_filters_are_combined(db_session, contract_scenario):
    s = contract_scenario
    views, total = repository.list_accessible_contracts(
        db_session, s.owner.id, now=datetime.now(UTC), role=ContractRole.OWNER,
        status=ContractStatus.ARCHIVED, property_id=s.property.id,
    )
    assert total == 1 and contract_ids(views) == {s.archived.id}
    views, total = repository.list_accessible_contracts(
        db_session, s.owner.id, now=datetime.now(UTC), role=ContractRole.TENANT,
    )
    assert total == 1 and contract_ids(views) == {s.reversed_roles.id}


def test_pagination_is_deterministic(db_session, contract_scenario):
    s = contract_scenario
    pages = [repository.list_accessible_contracts(
        db_session, s.owner.id, now=datetime.now(UTC), limit=1, offset=offset,
    ) for offset in range(4)]
    assert all(total == 3 for _, total in pages)
    assert len({views[0].contract.id for views, _ in pages[:3]}) == 3
    assert pages[3][0] == []


def test_detail_loads_participants_and_inventory(db_session, contract_scenario):
    s = contract_scenario
    view = repository.get_accessible_contract(
        db_session, s.draft.id, s.tenant.id, now=datetime.now(UTC),
    )
    assert view.my_role == ContractRole.TENANT
    assert view.has_tenant and not view.has_items
    assert view.inventory.revision == 1
    assert {p.user.full_name for p in view.contract.participants} == {"Владелец", "Арендатор"}


def test_outsider_manager_and_unknown_are_indistinguishable(db_session, contract_scenario):
    s = contract_scenario
    for contract_id, actor_id in [
        (s.draft.id, s.outsider.id), (s.foreign.id, s.manager_only.id), (uuid4(), s.owner.id),
    ]:
        assert repository.get_accessible_contract(
            db_session, contract_id, actor_id, now=datetime.now(UTC),
        ) is None


def test_inactive_member_not_visible(db_session, contract_scenario):
    s = contract_scenario
    s.owner.deactivated_at = datetime.now(UTC)
    db_session.flush()
    views, total = repository.list_accessible_contracts(
        db_session, s.owner.id, now=datetime.now(UTC),
    )
    assert not views and total == 0
    assert repository.get_accessible_contract(
        db_session, s.draft.id, s.owner.id, now=datetime.now(UTC),
    ) is None


def test_lock_unknown_contract(db_session):
    with pytest.raises(NotFoundError):
        repository.lock_contract(db_session, uuid4())
