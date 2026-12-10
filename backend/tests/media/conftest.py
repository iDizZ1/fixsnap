from datetime import UTC, datetime

import pytest
from fastapi.testclient import TestClient

from app.db.session import get_db
from app.integrations.storage.config import StorageSettings, get_storage_settings
from app.main import create_app
from app.modules.auth.dependencies import get_configured_auth_settings
from app.modules.auth.sessions import create_session
from app.modules.media.config import MediaSettings, get_media_settings
from app.modules.media.enums import TargetKind
from app.modules.media.repository import Target
from tests.inventory.helpers import make_scenario
from tests.media.helpers import RecordingStorage


@pytest.fixture
def scenario(db_session):
    value = make_scenario(db_session)
    db_session.commit()
    return value


@pytest.fixture
def photo_targets(scenario):
    return {
        TargetKind.ROOM: Target(scenario.contract.id, TargetKind.ROOM, scenario.room.id),
        TargetKind.ITEM: Target(scenario.contract.id, TargetKind.ITEM, scenario.item.id),
    }


@pytest.fixture
def storage(tmp_path):
    return RecordingStorage(tmp_path)


@pytest.fixture
def storage_settings(tmp_path, monkeypatch):
    monkeypatch.setenv("STORAGE_BACKEND", "local")
    monkeypatch.setenv("STORAGE_LOCAL_ROOT", str(tmp_path))
    monkeypatch.setenv("STORAGE_IMAGE_MAX_BYTES", str(10 * 1024 * 1024))
    get_storage_settings.cache_clear()
    try:
        yield StorageSettings()
    finally:
        get_storage_settings.cache_clear()


@pytest.fixture
def media_settings():
    return MediaSettings()


@pytest.fixture
def media_client(db_session, auth_settings, storage_settings, storage, media_settings):
    from app.modules.media.router import get_storage_factory

    app = create_app()
    app.dependency_overrides[get_db] = lambda: db_session
    app.dependency_overrides[get_configured_auth_settings] = lambda: auth_settings
    app.dependency_overrides[get_storage_factory] = lambda: lambda: storage
    app.dependency_overrides[get_media_settings] = lambda: media_settings

    def headers_for(actor, *, now=None):
        tokens = create_session(db_session, auth_settings, actor.id, now=now or datetime.now(UTC))
        db_session.commit()
        return {"Authorization": f"Bearer {tokens.access_token}"}

    with TestClient(app) as client:
        yield client, headers_for
