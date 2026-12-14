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


@pytest.mark.parametrize("kind", ["REPAIRED", "PARTIALLY_REPAIRED", "NOT_REPAIRED"])
def test_result_history(db_session, active, assets, kind):
    from app.modules.maintenance import history
    from tests.maintenance.helpers import args, attach, draft, operation

    db = db_session
    ticket = draft(db, active)
    attach(db, operation(ticket), assets)
    target = db, *args(ticket)
    started = service.mutate(*target, Action.SUBMIT, dto.ChooseOption(
        expected_version=2, repair_option="SELF_REPAIR",
    ))
    assert started.status == "IN_PROGRESS"
    body = dict(result_kind=kind, resolution_text="Проверено", result_condition="NOT_WORKING")
    with pytest.raises(PhotosRequired):
        service.mutate(*target, Action.RESOLVE, dto.Resolve(expected_version=3, **body))
    attach(db, operation(started, "AFTER"), assets)
    result = service.mutate(*target, Action.RESOLVE, dto.Resolve(expected_version=4, **body))
    assert result.status == "RESOLVED"
    closed = service.mutate(*target, Action.CLOSE, dto.Close(expected_version=5))
    assert closed.status == "CLOSED" and closed.version == 6
    reader = db, active.owner.id, active.contract.id
    page = dto.Pagination()
    item = history.list_item_observations(*reader, active.item.id, page)
    assert [o.kind for o in item.items] == ["ISSUE_REPORTED", "REPAIR_RESULT"]
    assert item.original_condition == "GOOD"
    assert history.get_maintenance_history(*reader, page).total == 4
    assert history.list_requests(*reader, dto.Filters(offset=2)).total == 1


def test_urgent_choices(db_session, active, assets):
    from tests.maintenance.helpers import args, attach, draft, operation

    db = db_session
    ticket = draft(db, active, urgent=True)
    attach(db, operation(ticket), assets)
    for option in ("SELF_REPAIR", "RECORD_ONLY"):
        with pytest.raises(InvalidStateError):
            service.mutate(db, *args(ticket), Action.SUBMIT,
                           dto.ChooseOption(expected_version=2, repair_option=option))
    opened = service.mutate(db, *args(ticket), Action.SUBMIT,
                            dto.ChooseOption(expected_version=2, repair_option="NOTIFY_OWNER"))
    assert not opened.repair_options
    with pytest.raises(InvalidStateError):
        service.mutate(db, *args(ticket, active.owner.id), Action.RESPOND, dto.Respond(
            expected_version=3, owner_response="SELF_REPAIR_COMPENSATED", comment="Предложение",
        ))
