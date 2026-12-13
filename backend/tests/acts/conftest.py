import pytest

from tests.inventory.helpers import make_scenario
from tests.media import conftest as media_fixtures

storage = media_fixtures.storage
storage_settings = media_fixtures.storage_settings
media_settings = media_fixtures.media_settings


@pytest.fixture
def scenario(db_session):
    value = make_scenario(db_session)
    db_session.commit()
    return value


@pytest.fixture
def ready_act(db_session, scenario, storage, storage_settings, media_settings):
    from tests.acts.helpers import prepare_ready_act

    return prepare_ready_act(db_session, scenario, storage, storage_settings, media_settings)
