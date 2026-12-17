import pytest
from sqlalchemy import select

from app.modules.acts.models import ActRevision, ActSignature, SignatureChallenge
from app.modules.documents import sources
from app.modules.documents.models import ActDocument
from tests.acts import conftest as fixtures
from tests.acts.helpers import issue, sign

ready_act = fixtures.ready_act
scenario = fixtures.scenario


def test_enqueue_failure_rolls_back(db_session, ready_act, scenario, auth_settings, monkeypatch):
    db = db_session
    act = ready_act.act
    cid = scenario.contract.id
    sign(db, scenario.owner.id, cid, act, auth_settings)
    uid = scenario.tenant.id
    code = issue(db, uid, cid, act, auth_settings)

    def broken(*args):
        raise RuntimeError("Сбой очереди")

    monkeypatch.setattr(sources, "enqueue_signed_act", broken)
    with pytest.raises(RuntimeError):
        sign(db, uid, cid, act, auth_settings, code)
    assert db.get(SignatureChallenge, code.challenge_id).consumed_at is None
    assert db.get(ActRevision, act.id).state == "PREPARED"
    assert len(db.scalars(select(ActSignature)).all()) == 1
    assert db.scalar(select(ActDocument)) is None
