import pytest
from sqlalchemy import func, select

from app.core.exceptions import InvalidStateError, NotFoundError, PermissionDeniedError
from app.modules.contracts.enums import ContractStatus
from app.modules.maintenance import schemas as dto
from app.modules.maintenance import service
from app.modules.maintenance.enums import Action
from app.modules.maintenance.exceptions import PhotosRequired, RequestQuotaExceeded, VersionConflict
from app.modules.maintenance.models import MaintenanceEvent


def test_private_draft(db_session, active):
    db = db_session
    tenant, owner, contract = active.tenant.id, active.owner.id, active.contract.id
    body = dto.CreateDraft(inventory_item_id=active.item.id, description="Поломка")
    with pytest.raises(PermissionDeniedError):
        service.create(db, owner, contract, body)
    ticket = service.create(db, tenant, contract, body)
    assert ticket.version == 1 and not ticket.repair_options
    with pytest.raises(NotFoundError):
        service.read(db, owner, contract, ticket.id)
    args = db, tenant, contract, ticket.id
    patch = dto.UpdateDraft(expected_version=1, description="Уточнение", is_urgent=True)
    updated = service.mutate(*args, Action.EDIT_DRAFT, patch)
    assert updated.version == 2 and updated.description == "Уточнение"
    with pytest.raises(VersionConflict) as error:
        service.mutate(*args, Action.EDIT_DRAFT, patch)
    assert error.value.details == {"current_version": 2}
    with pytest.raises(PhotosRequired):
        service.mutate(*args, Action.SUBMIT, dto.ChooseOption(
            expected_version=2, repair_option="NOTIFY_OWNER",
        ))
    assert db.scalar(select(func.count()).select_from(MaintenanceEvent)) == 2
    active.contract.lifecycle_status = ContractStatus.CHECKOUT
    db.commit()
    assert service.read(*args).allowed_actions == [Action.CANCEL]
    with pytest.raises(InvalidStateError):
        service.mutate(*args, Action.EDIT_DRAFT, patch)
    result = service.mutate(*args, Action.CANCEL, dto.Command(expected_version=2))
    assert result.status == "CANCELLED" and not result.allowed_actions
    assert result.version == 3


def test_draft_quota(db_session, active):
    args = (db_session, active.tenant.id, active.contract.id,
            dto.CreateDraft(inventory_item_id=active.item.id, description="Проблема"))
    for _ in range(5):
        service.create(*args)
    with pytest.raises(RequestQuotaExceeded):
        service.create(*args)
