from uuid import uuid4

import pytest
from alembic.config import Config
from sqlalchemy import MetaData, Table, func, select
from sqlalchemy.exc import DBAPIError, IntegrityError
from sqlalchemy.orm import Session

from alembic import command
from app.core.config import BACKEND_DIR
from app.modules.inspections import schemas, service
from app.modules.inspections.models import Inspection, InspectionTask
from tests.inspections.conftest import activate


@pytest.mark.usefixtures("before_documents")
def test_upgrade_and_protected_downgrade(concurrent_auth_engine, assets, auth_settings):
    engine = concurrent_auth_engine
    with Session(engine) as db:
        scenario = activate(db, assets, auth_settings)
        owner, tenant, contract = scenario.owner.id, scenario.tenant.id, scenario.contract.id
        item, room = scenario.item.id, scenario.room.id
    config = Config(str(BACKEND_DIR / "alembic.ini"))
    with engine.begin() as connection:
        config.attributes["connection"] = connection
        command.downgrade(config, "0007_maintenance")
        metadata = MetaData()
        tables = [Table(name, metadata, autoload_with=connection) for name in (
            "users", "contracts", "inventories", "inventory_items", "media_files",
            "media_uploads", "review_evidence_files", "act_revisions", "act_signatures",
            "maintenance_requests", "maintenance_events", "maintenance_photos", "item_observations",
        )]
        assert "inspection_id" not in tables[-1].c
        revision = connection.scalar(select(metadata.tables["act_revisions"].c.id))
        request, event = uuid4(), uuid4()
        connection.execute(tables[-4].insert().values(
            id=request, inventory_item_id=item, move_in_revision_id=revision,
            created_by_user_id=tenant, description="Проблема", status="OPEN",
            repair_option="NOTIFY_OWNER", version=3, submitted_at=func.clock_timestamp(),
        ))
        connection.execute(tables[-3].insert().values(
            id=event, request_id=request, actor_id=tenant, request_version=3,
            event_type="SUBMITTED", from_status="DRAFT", to_status="OPEN",
            payload={}, created_at=func.clock_timestamp(),
        ))
        connection.execute(tables[-1].insert().values(
            id=uuid4(), inventory_item_id=item, maintenance_request_id=request, event_id=event,
            reported_by_user_id=tenant, kind="ISSUE_REPORTED", note="Проблема",
            observed_at=func.clock_timestamp(),
        ))

        def snapshot():
            return [connection.execute(select(t).order_by(t.c.id)).all() for t in tables]

        before = snapshot()
        command.upgrade(config, "0008_inspections")
        assert snapshot() == before
        command.downgrade(config, "0007_maintenance")
        assert snapshot() == before
        command.upgrade(config, "head")
        command.check(config)
    with Session(engine) as db:
        card = service.create(db, owner, contract, schemas.Create(room_ids=[room]))
    with pytest.raises(DBAPIError, match="Нельзя удалить историю осмотров"):
        with engine.begin() as connection:
            config.attributes["connection"] = connection
            command.downgrade(config, "0007_maintenance")
    with Session(engine) as db:
        assert db.get(Inspection, card.id).version == 1


def test_named_constraints(active, db_session):
    db = db_session
    card = service.create(db, active.owner.id, active.contract.id,
                          schemas.Create(room_ids=[active.room.id]))
    row = db.get(Inspection, card.id)
    with pytest.raises(IntegrityError) as exc, db.begin_nested():
        row.version = 0
        db.flush()
    assert exc.value.orig.diag.constraint_name == "ck_inspections_version"
    with pytest.raises(IntegrityError) as exc, db.begin_nested():
        data = {c.name: getattr(row, c.name) for c in Inspection.__table__.columns}
        db.add(Inspection(**(data | {"id": uuid4()})))
        db.flush()
    assert exc.value.orig.diag.constraint_name == "uq_inspections_open"
    with pytest.raises(IntegrityError) as exc, db.begin_nested():
        task = db.scalar(select(InspectionTask).where(InspectionTask.inspection_id == card.id))
        task.inspection_room_id = uuid4()
        db.flush()
    assert exc.value.orig.diag.constraint_name == "fk_inspection_tasks_room"
