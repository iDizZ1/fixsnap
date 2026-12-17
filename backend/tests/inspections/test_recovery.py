import pytest
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from app.core.exceptions import ServiceUnavailableError
from app.modules.inspections import repository as repo
from app.modules.inspections import schemas, service
from app.modules.inspections.models import Inspection
from tests.inspections.conftest import activate
from tests.inspections.helpers import attach, command
from tests.media.helpers import journal


@pytest.mark.parametrize("stage,persist", [(1, True), (1, False), (2, True), (2, False)])
def test_lost_confirmation(concurrent_auth_engine, assets, auth_settings, stage, persist):
    engine = concurrent_auth_engine
    with Session(engine) as db:
        s = activate(db, assets, auth_settings)
        cid, tenant = s.contract.id, s.tenant.id
        req = schemas.Create(room_ids=[s.room.id])
        card = service.create(db, s.owner.id, cid, req)
        card = service.mutate(db, tenant, cid, card.id, "START",
                              schemas.Command(expected_version=1))
        task = next(iter(repo.View(db, repo.get(db, tenant, cid, card.id), tenant).tasks))
        cmd = command(db, card, task)

    class LostReply(Session):
        commits = 0

        def commit(self):
            self.commits += 1
            if self.commits == stage:
                if persist:
                    super().commit()
                raise OperationalError(None, None, RuntimeError("Нет подтверждения"))
            return super().commit()

    with LostReply(engine) as db:
        if persist:
            assert attach(db, cmd, assets).inspection_version == 3
        else:
            with pytest.raises(ServiceUnavailableError):
                attach(db, cmd, assets)
    with Session(engine) as db:
        assert db.get(Inspection, card.id).version == 2 + persist
        if persist or stage == 2:
            assert journal(db, cmd.client_id).state == ("READY" if persist else "CLEANUP_PENDING")
