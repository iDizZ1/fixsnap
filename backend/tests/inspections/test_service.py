import pytest

from app.core.exceptions import PermissionDeniedError
from app.modules.inspections import schemas, service
from app.modules.inspections.exceptions import AlreadyOpen, NotReady, VersionConflict


def test_request_and_cancel(active, db_session):
    db = db_session
    user, owner, contract = active.tenant.id, active.owner.id, active.contract.id
    body = schemas.Create(room_ids=[active.room.id])
    with pytest.raises(PermissionDeniedError):
        service.create(db, user, contract, body)
    card = service.create(db, owner, contract, body)
    assert card.progress["total_tasks"] == 2 and card.version == 1
    with pytest.raises(AlreadyOpen):
        service.create(db, owner, contract, body)
    service.mutate(db, user, contract, card.id, "START", schemas.Command(expected_version=1))
    with pytest.raises(VersionConflict):
        service.mutate(db, user, contract, card.id, "SUBMIT", schemas.Command(expected_version=1))
    with pytest.raises(NotReady):
        service.mutate(db, user, contract, card.id, "SUBMIT", schemas.Command(expected_version=2))
    result = service.mutate(db, owner, contract, card.id, "CANCEL",
                            schemas.Cancel(expected_version=2, reason="Перенос"))
    assert result.status == "CANCELLED" and result.version == 3
    assert service.create(db, owner, contract, body).id != card.id
