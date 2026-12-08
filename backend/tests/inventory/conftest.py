import pytest

from tests.inventory.helpers import make_scenario


@pytest.fixture
def inventory_scenario(db_session):
    scenario = make_scenario(db_session)
    db_session.commit()
    return scenario
