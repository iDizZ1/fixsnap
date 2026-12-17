import pytest

from tests.inspections.conftest import activate
from tests.media import conftest as media

storage = media.storage
storage_settings = media.storage_settings
media_settings = media.media_settings
media_client = media.media_client


@pytest.fixture
def active(db_session, storage, storage_settings, media_settings, auth_settings):
    return activate(db_session, (storage, storage_settings, media_settings), auth_settings)
