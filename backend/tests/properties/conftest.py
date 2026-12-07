from dataclasses import dataclass

import pytest
from sqlalchemy.orm import Session

from app.modules.properties.models import Property
from app.modules.users.models import User
from tests.properties.helpers import add_contract, make_property, make_user


@dataclass(frozen=True)
class PropertyScenario:
    manager: User
    tenant: User
    outsider: User
    shared: Property
    managed_only: Property
    foreign: Property


@pytest.fixture
def property_scenario(db_session: Session) -> PropertyScenario:
    manager = make_user(db_session, "+79990000101")
    tenant = make_user(db_session, "+79990000102")
    outsider = make_user(db_session, "+79990000103")
    shared = make_property(db_session, manager, "Тестовая, 1")
    managed_only = make_property(db_session, manager, "Тестовая, 2")
    foreign = make_property(db_session, outsider, "Тестовая, 3")
    # Повторное участие не должно дублировать карточку; управляющий не всегда участник.
    add_contract(db_session, shared, manager, tenant)
    add_contract(db_session, shared, manager, tenant)
    add_contract(db_session, foreign, outsider)
    db_session.commit()
    return PropertyScenario(manager, tenant, outsider, shared, managed_only, foreign)
