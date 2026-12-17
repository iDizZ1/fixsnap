import pytest
from sqlalchemy.orm import sessionmaker

from app.modules.documents.sources import enqueue_signed_act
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
        doc = enqueue_signed_act(db, act.id)
        db.commit()
        return factory, doc.id
