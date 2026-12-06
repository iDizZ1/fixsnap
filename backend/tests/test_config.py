import pytest
from pydantic import ValidationError

from app.core.config import Settings


def test_postgres_settings() -> None:
    url = "postgresql+psycopg://test:placeholder@localhost/fixsnap"
    settings = Settings(database_url=url, _env_file=None)
    assert settings.database_url.get_secret_value() == url
    assert "placeholder" not in repr(settings)


def test_reject_other_driver() -> None:
    with pytest.raises(ValidationError):
        Settings(database_url="sqlite:///test.db", _env_file=None)
