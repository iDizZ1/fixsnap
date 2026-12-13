import pytest

from app.core.exceptions import InvalidStateError, NotFoundError
from app.modules.acts.models import ActRevision
from app.modules.maintenance import repository as repo


def test_signed_item(db_session, active, ready_act):
    ctx = repo.access(db_session, active.tenant.id, active.contract.id)
    item = repo.item_context(db_session, ctx, active.item.id)
    assert item.move_in_revision_id == ready_act.act.id
    assert item.original_condition == active.item.condition
    with pytest.raises(NotFoundError):
        repo.item_context(db_session, ctx, active.foreign_item.id)
    with pytest.raises(NotFoundError):
        repo.access(db_session, active.outsider.id, active.contract.id)
    db_session.get(ActRevision, item.move_in_revision_id).sha256 = "0" * 64
    db_session.flush()
    with pytest.raises(InvalidStateError):
        repo.item_context(db_session, ctx, active.item.id)
