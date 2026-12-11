import pytest

from tests.inventory.helpers import make_scenario
from tests.media import conftest as media_fixtures
from tests.reviews.helpers import prepare

media_client = media_fixtures.media_client
media_settings = media_fixtures.media_settings
storage = media_fixtures.storage
storage_settings = media_fixtures.storage_settings


@pytest.fixture
def scenario(db_session):
    value = make_scenario(db_session)
    db_session.commit()
    return value


@pytest.fixture
def ready(db_session, scenario, storage, storage_settings, media_settings):
    return prepare(db_session, scenario, storage, storage_settings, media_settings)
