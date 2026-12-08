from dataclasses import dataclass

import pytest
from sqlalchemy.orm import Session

from app.modules.contracts.enums import ContractStatus
from app.modules.contracts.models import Contract
from app.modules.properties.models import Property
from app.modules.users.models import User
from tests.contracts.helpers import make_contract, make_property, make_user


@dataclass(frozen=True)
class ContractScenario:
    owner: User
    tenant: User
    outsider: User
    manager_only: User
    property: Property
    draft: Contract
    archived: Contract
    reversed_roles: Contract
    foreign: Contract


@pytest.fixture
def contract_scenario(db_session: Session) -> ContractScenario:
    owner = make_user(db_session, "+79990000201", name="Владелец")
    tenant = make_user(db_session, "+79990000202", name="Арендатор")
    outsider = make_user(db_session, "+79990000203")
    manager_only = make_user(db_session, "+79990000204")
    property_ = make_property(db_session, owner)
    draft = make_contract(db_session, property_, owner, tenant=tenant)
    archived = make_contract(
        db_session, property_, owner, status=ContractStatus.ARCHIVED,
    )
    reversed_roles = make_contract(db_session, property_, tenant, tenant=owner)
    # Управление квартирой не предоставляет доступа к чужому договору.
    other = make_property(db_session, manager_only, "Тестовая, 2")
    foreign = make_contract(db_session, other, outsider)
    db_session.commit()
    return ContractScenario(owner, tenant, outsider, manager_only, property_, draft, archived,
                            reversed_roles, foreign)
