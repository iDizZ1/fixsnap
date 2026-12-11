from datetime import UTC, datetime
from io import BytesIO
from uuid import uuid4

import pytest
from sqlalchemy import func, select

from app.core.exceptions import InvalidStateError, RevisionConflictError, ServiceUnavailableError
from app.integrations.storage.exceptions import StorageWriteOutcomeUnknownError
from app.modules.inventory.schemas import MAX_REVISION, InventoryCommand
from app.modules.media.enums import TargetKind, UploadState
from app.modules.media.models import MediaUpload
from app.modules.media.repository import Target
from app.modules.media.service import upload
from app.modules.reviews import service
from app.modules.reviews.evidence import ReviewUpload
from app.modules.reviews.exceptions import SubmissionBlockedError
from app.modules.reviews.models import InventoryReview, ReviewEvidence
from app.modules.reviews.schemas import AdditionFields, ResolveCommand, RoundCommand
from tests.media.helpers import jpeg


def _submit(db, scenario, expected):
    return service.submit(
        db, scenario.owner.id, scenario.contract.id, InventoryCommand(expected_revision=expected),
    )


def _addition(scenario, round_result):
    return ReviewUpload(
        scenario.tenant.id, Target(scenario.contract.id, TargetKind.ROOM, scenario.room.id),
        AdditionFields(
            review_id=round_result.review_id, expected_revision=round_result.inventory_revision,
            client_upload_id=uuid4(), source="CAMERA", name="Светильник", condition="GOOD",
        ),
    )


def test_inactive_tenant_and_overflow_are_atomic(db_session, scenario, ready):
    db = db_session
    scenario.tenant.deactivated_at = datetime.now(UTC)
    db.commit()
    with pytest.raises(SubmissionBlockedError) as error:
        _submit(db, scenario, ready)
    assert {"code": "NO_TENANT"} in error.value.details["submission_blockers"]
    scenario.tenant.deactivated_at = None
    scenario.inventory.revision = MAX_REVISION
    db.commit()
    with pytest.raises(RevisionConflictError):
        _submit(db, scenario, ready)
    with pytest.raises(InvalidStateError):
        _submit(db, scenario, MAX_REVISION)
    assert scenario.inventory.status == "DRAFT"
    assert db.scalar(select(func.count()).select_from(InventoryReview)) == 0


def test_empty_rooms_are_ready(db_session, scenario, ready):
    db = db_session
    db.delete(scenario.item)
    db.delete(scenario.other_item)
    db.commit()
    submitted = _submit(db, scenario, ready)
    read = service.read_current(db, scenario.tenant.id, scenario.contract.id)
    assert read.review_ready and read.progress.total == 0
    assert len(read.rooms) == 2
    snapshot = service.read_round(
        db, scenario.tenant.id, scenario.contract.id, submitted.review_id,
    )
    assert not snapshot.items
    assert {room["room_id"] for room in snapshot.rooms_snapshot} == {
        str(scenario.room.id), str(scenario.other_room.id),
    }
    assert all(room["name"] and len(room["photos"]) == 1 for room in snapshot.rooms_snapshot)
    assert all(len(room["photos"][0]["sha256"]) == 64 for room in snapshot.rooms_snapshot)
    with pytest.raises(InvalidStateError):
        service.confirm_room(
            db, scenario.tenant.id, scenario.contract.id, scenario.room.id,
            RoundCommand(
                review_id=submitted.review_id, expected_revision=submitted.inventory_revision,
            ),
        )


def test_inactive_second_participant_disables_readiness_and_mutations(db_session, scenario, ready):
    db = db_session
    result = _submit(db, scenario, ready)
    for target in (scenario.item, scenario.other_item):
        confirmed = service.confirm(
            db, scenario.tenant.id, scenario.contract.id, target.id,
            RoundCommand(review_id=result.review_id, expected_revision=result.inventory_revision),
        )
        result.inventory_revision = confirmed.inventory_revision
    scenario.tenant.deactivated_at = datetime.now(UTC)
    db.commit()
    current = service.read_current(db, scenario.owner.id, scenario.contract.id)
    assert not current.review_ready and current.progress.confirmed == 2
    with pytest.raises(InvalidStateError):
        service.resolve(
            db, scenario.owner.id, scenario.contract.id, scenario.item.id,
            ResolveCommand(
                review_id=result.review_id, expected_revision=result.inventory_revision,
                decision="ACCEPT_CHANGE",
            ),
        )


def test_failed_evidence_upload_does_not_create_item(
    db_session, scenario, ready, storage, storage_settings, media_settings, monkeypatch,
):
    db = db_session
    submitted = _submit(db, scenario, ready)
    command = _addition(scenario, submitted)

    def put_error(*args, **kwargs):
        raise StorageWriteOutcomeUnknownError()

    monkeypatch.setattr(storage, "put", put_error)
    with pytest.raises(ServiceUnavailableError):
        upload(db, command, BytesIO(jpeg()), "image/jpeg", media_settings, storage_settings,
               lambda: storage)
    journal = db.scalar(
        select(MediaUpload).where(MediaUpload.client_upload_id == command.client_id),
    )
    assert journal.state == UploadState.CLEANUP_PENDING
    assert db.scalar(select(func.count()).select_from(ReviewEvidence)) == 0
    current = service.read_current(db, scenario.tenant.id, scenario.contract.id)
    assert current.inventory_revision == submitted.inventory_revision
    assert current.progress.total == 2
