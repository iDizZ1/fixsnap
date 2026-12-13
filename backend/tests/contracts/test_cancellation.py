import pytest
from sqlalchemy import event, func, select

from app.core.exceptions import InvalidStateError, NotFoundError, PermissionDeniedError
from app.modules.contracts import service
from app.modules.contracts.enums import ContractRole, ContractStatus
from app.modules.contracts.permissions import ContractPermission
from app.modules.inventory.enums import InventoryStatus
from app.modules.invitations.enums import InvitationStatus
from app.modules.invitations.models import ContractInvitation
from tests.contracts.helpers import contract_counts, make_contract, make_invitation


@pytest.mark.parametrize("expired", [False, True])
def test_cancel_closes_pending_invitation_without_deleting_history(
    db_session, contract_scenario, expired,
):
    s = contract_scenario
    contract = make_contract(db_session, s.property, s.owner)
    invitation = make_invitation(db_session, contract, s.owner, s.tenant, expired=expired)
    history = make_invitation(db_session, contract, s.owner, s.tenant,
                              status=InvitationStatus.REVOKED)
    db_session.commit()
    history_revoked_at = history.revoked_at
    before = contract_counts(db_session)
    detail = service.get_contract(db_session, s.owner, contract.id)
    assert ContractPermission.CANCEL_CONTRACT in detail.allowed_actions
    assert (ContractPermission.REVOKE_INVITATION in detail.allowed_actions) == (not expired)
    result = service.cancel_contract_draft(db_session, s.owner, contract.id)
    assert result.lifecycle_status == ContractStatus.CANCELLED
    assert result.archived_at is None and result.inventory_revision == 1
    assert ContractPermission.CANCEL_CONTRACT not in result.allowed_actions
    assert ContractPermission.EDIT_INVENTORY not in result.allowed_actions
    assert ContractPermission.CREATE_INVITATION not in result.allowed_actions
    db_session.refresh(invitation)
    db_session.refresh(history)
    assert invitation.status == (InvitationStatus.EXPIRED if expired else InvitationStatus.REVOKED)
    assert (invitation.revoked_at is None) == expired
    assert history.revoked_at == history_revoked_at and history.status == InvitationStatus.REVOKED
    assert contract_counts(db_session) == before
    with pytest.raises(InvalidStateError):
        service.cancel_contract_draft(db_session, s.owner, contract.id)


def test_joined_tenant_prevents_cancellation(db_session, contract_scenario):
    s = contract_scenario
    before = service.get_contract(db_session, s.owner, s.draft.id)
    assert ContractPermission.CANCEL_CONTRACT not in before.allowed_actions
    assert ContractPermission.CREATE_INVITATION not in before.allowed_actions
    assert ContractPermission.REISSUE_INVITATION not in before.allowed_actions
    with pytest.raises(InvalidStateError):
        service.cancel_contract_draft(db_session, s.owner, s.draft.id)
    assert service.get_contract(db_session, s.owner, s.draft.id) == before


def test_cancel_requires_owner_before_lock(db_session, contract_scenario, monkeypatch):
    s = contract_scenario

    def forbidden_lock(*args):
        pytest.fail("Запрещённый запрос попытался заблокировать договор")

    monkeypatch.setattr(service.repository, "lock_contract", forbidden_lock)
    with pytest.raises(PermissionDeniedError):
        service.cancel_contract_draft(db_session, s.tenant, s.draft.id)
    with pytest.raises(NotFoundError):
        service.cancel_contract_draft(db_session, s.outsider, s.draft.id)


def test_cancel_refuses_inventory_under_review(db_session, contract_scenario):
    s = contract_scenario
    contract = make_contract(db_session, s.property, s.owner)
    contract.inventory.status = InventoryStatus.IN_REVIEW
    db_session.commit()
    with pytest.raises(InvalidStateError):
        service.cancel_contract_draft(db_session, s.owner, contract.id)
    assert contract.lifecycle_status == ContractStatus.DRAFT


def test_cancel_rollback_restores_invitation_and_contract(db_session, contract_scenario):
    s = contract_scenario
    contract = make_contract(db_session, s.property, s.owner)
    invitation = make_invitation(db_session, contract, s.owner, s.tenant)
    db_session.commit()

    def fail_update(*args):
        raise RuntimeError("Искусственный сбой закрытия приглашения")

    event.listen(ContractInvitation, "before_update", fail_update)
    try:
        with pytest.raises(RuntimeError, match="Искусственный сбой"):
            service.cancel_contract_draft(db_session, s.owner, contract.id)
    finally:
        event.remove(ContractInvitation, "before_update", fail_update)
    assert contract.lifecycle_status == ContractStatus.DRAFT
    assert invitation.status == InvitationStatus.PENDING
    assert invitation.revoked_at is None


def test_participant_list_is_member_scoped(db_session, contract_scenario):
    s = contract_scenario
    owner_view = service.get_contract_participants(db_session, s.owner, s.draft.id)
    assert owner_view == service.get_contract_participants(db_session, s.tenant, s.draft.id)
    assert [(p.user_id, p.role) for p in owner_view.items] == [
        (s.owner.id, ContractRole.OWNER), (s.tenant.id, ContractRole.TENANT),
    ]
    now = db_session.scalar(select(func.clock_timestamp()))
    assert all(p.joined_at <= now for p in owner_view.items)
    with pytest.raises(NotFoundError):
        service.get_contract_participants(db_session, s.outsider, s.draft.id)
