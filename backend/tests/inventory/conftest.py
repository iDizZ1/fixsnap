import pytest

from tests.inventory.helpers import make_scenario


@pytest.fixture
def inventory_scenario(db_session):
    scenario = make_scenario(db_session)
    db_session.commit()
    return scenario


@pytest.fixture
def inventory_api_client(db_session, auth_settings):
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
