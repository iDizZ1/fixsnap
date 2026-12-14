import pytest
from pydantic import ValidationError
from sqlalchemy import func

from app.core.exceptions import InvalidStateError
from app.modules.contracts.enums import ContractStatus
from app.modules.maintenance import schemas as dto
from app.modules.maintenance import service
from app.modules.maintenance.enums import Action
from app.modules.maintenance.evidence import PhotoFields
from app.modules.media.enums import UploadState
from app.modules.media.exceptions import MediaQuotaError, UploadConflictError
from tests.maintenance.helpers import args, attach, draft, operation
from tests.media.helpers import journal


@pytest.mark.parametrize("data", [
    {"phase": "UNKNOWN"}, {"expected_version": "0"}, {"expected_version": "1.1"},
    {"captured_at": "2026-12-12T10:10:10"}, {"longitude": "0"}, {"latitude": "0"},
    {"expected_revision": 1}, {"angle_key": "а" * 65}, {"source": "OTHER"},
])
def test_invalid_photo_fields(data):
    from uuid import uuid4

    fields = dict(source="CAMERA", phase="BEFORE", client_upload_id=uuid4(), expected_version="1")
    with pytest.raises(ValidationError):
        PhotoFields.model_validate(fields | data)


def test_replay_after_archive(db_session, active, assets):
    db = db_session
    ticket = draft(db, active)
    cmd = operation(ticket)
    revision = active.inventory.revision
    photo = attach(db, cmd, assets)
    assert photo.request_version == 2
    assert attach(db, cmd, assets) == photo
    with pytest.raises(UploadConflictError):
        attach(db, cmd, assets, "blue")
    other = draft(db, active)
    with pytest.raises(UploadConflictError):
        attach(db, operation(other, client=cmd.client_id), assets)
    result = service.mutate(db, *args(ticket), Action.SUBMIT, dto.ChooseOption(
        expected_version=2, repair_option="RECORD_ONLY",
    ))
    assert result.status == "CLOSED" and result.version == 3
    assert result.resolved_at is None and result.result_kind == "RECORDED_ONLY"
    active.contract.archived_at = func.clock_timestamp()
    active.contract.lifecycle_status = ContractStatus.ARCHIVED
    db.commit()
    assert attach(db, cmd, assets) == photo
    assert active.inventory.revision == revision
    assert len(assets[0].put_keys) == 3


def test_quota_and_cancel(db_session, active, assets):
    db = db_session
    ticket = draft(db, active)
    with pytest.raises(InvalidStateError):
        attach(db, operation(ticket, "AFTER"), assets)
    for _ in range(5):
        cmd = operation(ticket)
        attach(db, cmd, assets)
        ticket = service.read(db, *args(ticket))
    assert Action.ADD_BEFORE not in ticket.allowed_actions
    with pytest.raises(MediaQuotaError):
        attach(db, operation(ticket), assets)
    cancelled = service.mutate(db, *args(ticket), Action.CANCEL, dto.Command(expected_version=6))
    assert cancelled.version == 7 and not cancelled.photos
    assert journal(db, cmd.client_id).state == UploadState.CLEANUP_PENDING
    with pytest.raises(UploadConflictError):
        attach(db, cmd, assets)
    assert not assets[0].delete_keys
