from uuid import uuid4

import pytest
from alembic.config import Config
from sqlalchemy import MetaData, Table, inspect, select
from sqlalchemy.exc import DBAPIError, IntegrityError
from sqlalchemy.orm import Session

from alembic import command
from app.core.config import BACKEND_DIR
from app.modules.maintenance.models import MaintenanceRequest
from tests.acts.helpers import prepare_ready_act, sign
from tests.inventory.helpers import make_scenario


@pytest.mark.usefixtures("before_documents")
def test_upgrade_preserves_signed_act(
    concurrent_auth_engine, storage, storage_settings, media_settings, auth_settings,
):
    engine = concurrent_auth_engine
    with Session(engine) as db:
        scenario = make_scenario(db)
        act = prepare_ready_act(db, scenario, storage, storage_settings, media_settings).act
        for actor in (scenario.owner, scenario.tenant):
            sign(db, actor.id, scenario.contract.id, act, auth_settings)
        author, item = scenario.tenant.id, scenario.item.id
    config = Config(str(BACKEND_DIR / "alembic.ini"))
    with engine.begin() as connection:
        config.attributes["connection"] = connection
        command.downgrade(config, "0006_acts")
        assert "maintenance_requests" not in inspect(connection).get_table_names()
        metadata = MetaData()
        tables = [Table(name, metadata, autoload_with=connection) for name in (
            "users", "contracts", "inventories", "inventory_items", "media_files",
            "media_uploads", "review_evidence_files", "act_revisions", "act_signatures",
        )]
        uploads = metadata.tables["media_uploads"]
        assert "maintenance_request_id" not in uploads.c
        # Резерв на исторической схеме не зависит от полей текущей ORM.
        old = dict(connection.execute(select(uploads)).mappings().first())
        old.update(id=uuid4(), media_id=uuid4(), client_upload_id=uuid4(),
                   storage_key=str(uuid4()), state="DELETED")
        connection.execute(uploads.insert().values(**old))

        def snapshot():
            return [connection.execute(select(t).order_by(t.c.id)).all() for t in tables]

        before = snapshot()
        command.upgrade(config, "0007_maintenance")
        assert snapshot() == before
        command.upgrade(config, "head")
        assert snapshot() == before
        command.check(config)
        connection.execute(MaintenanceRequest.__table__.insert().values(
            inventory_item_id=item, move_in_revision_id=act.id, created_by_user_id=author,
            description="Проблема", status="DRAFT",
        ))
    with pytest.raises(DBAPIError, match="Нельзя удалить историю"):
        with engine.begin() as connection:
            config.attributes["connection"] = connection
            command.downgrade(config, "0006_acts")
    with engine.connect() as connection:
        assert connection.scalar(select(MaintenanceRequest.id))


@pytest.mark.parametrize(("change", "constraint"), [
    ({"version": 0}, "positive_version"),
    ({"description": " "}, "description_length"),
    ({"status": "CANCELLED"}, "transition_dates"),
    ({"status": "OPEN"}, "publication"),
    ({"result_kind": "REPAIRED"}, "result_state"),
])
def test_request_constraints(db_session, active, ready_act, change, constraint):
    data = dict(inventory_item_id=active.item.id, move_in_revision_id=ready_act.act.id,
                created_by_user_id=active.tenant.id, description="Сломано", status="DRAFT")
    with pytest.raises(IntegrityError) as error, db_session.begin_nested():
        db_session.add(MaintenanceRequest(**(data | change)))
        db_session.flush()
    assert error.value.orig.diag.constraint_name == "ck_maintenance_requests_" + constraint
