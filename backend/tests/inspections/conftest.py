from datetime import timedelta

import pytest
from sqlalchemy import func, select

from tests.acts.helpers import prepare_ready_act, sign
from tests.inventory.helpers import make_scenario
from tests.media import conftest as media

storage = media.storage
storage_settings = media.storage_settings
media_settings = media.media_settings
media_client = media.media_client


@pytest.fixture
def assets(storage, storage_settings, media_settings):
    return storage, storage_settings, media_settings


def activate(db, assets, auth_settings):
    from tests.acts import helpers

    scenario = make_scenario(db)
    with pytest.MonkeyPatch.context() as patch:
        original = helpers.complete_terms

        def terms(session, value):
            original(session, value)
            today = session.scalar(select(func.clock_timestamp())).date()
            value.contract.starts_on = today - timedelta(days=10)
            value.contract.ends_on = today + timedelta(days=30)
            session.commit()

        patch.setattr(helpers, "complete_terms", terms)
        act = prepare_ready_act(db, scenario, *assets).act
    for actor in (scenario.owner, scenario.tenant):
        sign(db, actor.id, scenario.contract.id, act, auth_settings)
    return scenario


@pytest.fixture
def active(db_session, assets, auth_settings):
    return activate(db_session, assets, auth_settings)
