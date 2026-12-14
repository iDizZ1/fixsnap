import pytest

from tests.acts import conftest as acts
from tests.acts.helpers import sign
from tests.media import conftest as media

storage = acts.storage
storage_settings = acts.storage_settings
media_settings = acts.media_settings
scenario = acts.scenario
ready_act = acts.ready_act
media_client = media.media_client


@pytest.fixture
def active(db_session, scenario, ready_act, auth_settings):
    for actor in (scenario.owner, scenario.tenant):
        sign(db_session, actor.id, scenario.contract.id, ready_act.act, auth_settings)
    return scenario


@pytest.fixture
def assets(storage, storage_settings, media_settings):
    return storage, storage_settings, media_settings
