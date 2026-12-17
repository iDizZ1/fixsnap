import pytest

from app.modules.acts.service import mutation
from app.modules.checkout import schemas, state


def test_schedule_and_start(active, db_session):
    db = db_session
    cid = active.contract.id
    with pytest.raises(state.NotAvailable), mutation(db):
        state.load(db, active.tenant.id, cid).schedule(schemas.Start(expected_version=0), True)
    with mutation(db):
        checkout = state.load(db, active.owner.id, cid, True)
        checkout.schedule(schemas.Schedule(
            expected_version=0, planned_checkout_on=checkout.today, reason="Раньше",
        ), False)
    with mutation(db):
        checkout = state.load(db, active.tenant.id, cid)
        checkout.schedule(schemas.Start(expected_version=1), True)
    current = state.load(db, active.owner.id, cid)
    assert current.lifecycle == "CHECKOUT"
    assert current.obj.version == 2 and len(current.tasks) == 4
    assert current.end > current.planned
