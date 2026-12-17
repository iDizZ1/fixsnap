import pytest
from sqlalchemy import select
from sqlalchemy.orm import sessionmaker

from app.modules.documents.models import ActDocument
from tests.acts import conftest as fixtures
from tests.acts.helpers import sign
from tests.acts.test_postgres import _prepare_committed

storage = fixtures.storage
storage_settings = fixtures.storage_settings
media_settings = fixtures.media_settings


@pytest.fixture
def signed(concurrent_auth_engine, storage, storage_settings, media_settings, auth_settings):
    factory = sessionmaker(concurrent_auth_engine, expire_on_commit=False)
    ids, act, codes = _prepare_committed(
        concurrent_auth_engine, storage, storage_settings, media_settings, auth_settings,
    )
    with factory() as db:
        for actor, code in zip(ids[:2], codes, strict=True):
            sign(db, actor, ids[2], act, auth_settings, code)
            if actor == ids[0]:
                assert db.scalar(select(ActDocument)) is None
        doc = db.scalars(select(ActDocument)).one()
        assert len(doc.render_manifest["signatures"]) == 2
        return factory, doc.id
