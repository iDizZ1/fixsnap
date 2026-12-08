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


@pytest.fixture
def contract_api_client(db_session, auth_settings):
    from datetime import UTC, datetime

    from fastapi.testclient import TestClient

    from app.db.session import get_db
    from app.main import create_app
    from app.modules.auth.dependencies import get_configured_auth_settings
    from app.modules.auth.sessions import create_session

    app = create_app()
    app.dependency_overrides[get_db] = lambda: db_session
    app.dependency_overrides[get_configured_auth_settings] = lambda: auth_settings

    def headers_for(actor, *, now=None):
        tokens = create_session(db_session, auth_settings, actor.id, now=now or datetime.now(UTC))
        db_session.commit()
        return {"Authorization": f"Bearer {tokens.access_token}"}

    with TestClient(app) as client:
        yield client, headers_for
