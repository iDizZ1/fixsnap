import pytest
from alembic.config import Config
from sqlalchemy import MetaData, Table, select
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import Session, sessionmaker

from alembic import command
from app.core.config import BACKEND_DIR
from app.modules.documents.models import ActDocument
from app.scripts.documents import backfill
from tests.acts.helpers import sign
from tests.acts.test_postgres import _prepare_committed


@pytest.mark.usefixtures("before_documents")
def test_upgrade_existing_act(concurrent_auth_engine, storage, storage_settings,
                              media_settings, auth_settings):
    engine = concurrent_auth_engine
    ids, act, codes = _prepare_committed(engine, storage, storage_settings,
                                         media_settings, auth_settings)
    with Session(engine) as db:
        for actor, code in zip(ids[:2], codes, strict=True):
            sign(db, actor, ids[2], act, auth_settings, code)
    config = Config(str(BACKEND_DIR / "alembic.ini"))
    with engine.begin() as conn:
        config.attributes["connection"] = conn
        command.downgrade(config, "0009_checkout")
        revisions = Table("act_revisions", MetaData(), autoload_with=conn)
        assert conn.scalar(select(revisions.c.sha256)) == act.sha256
        command.upgrade(config, "0010_documents")
        assert conn.scalar(select(revisions.c.sha256)) == act.sha256
        command.upgrade(config, "head")
        command.check(config)
    factory = sessionmaker(engine)
    assert backfill(factory, 10)["missing"] == 1
    assert backfill(factory, 10, True)["created"] == 1
    assert not backfill(factory, 10, True)["created"]
    with pytest.raises(DBAPIError, match="Откат уничтожит документы"), engine.begin() as conn:
        config.attributes["connection"] = conn
        command.downgrade(config, "0009_checkout")
    with factory() as db:
        assert db.scalar(select(ActDocument.source_snapshot_sha256)) == act.sha256
