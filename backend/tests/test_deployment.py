import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.core.deployment import DeploymentSettings, validate_deployment
from app.main import create_app


@pytest.fixture
def staging_env(monkeypatch, tmp_path):
    values = {
        "DEPLOY_ENABLED": "true",
        "DEPLOY_HOST": "fixsnap.staging.test",
        "AUTH_ENV": "production",
        "AUTH_OTP_PROVIDER": "fake",
        "AUTH_ALLOW_FAKE_OTP_IN_PRODUCTION": "true",
        "AUTH_JWT_SECRET": "j" * 32,
        "AUTH_OTP_HMAC_SECRET": "o" * 32,
        "AUTH_RATE_LIMIT_SECRET": "r" * 32,
        "INVITATION_CODE_HMAC_SECRET": "i" * 32,
        "INVITATION_RATE_LIMIT_SECRET": "l" * 32,
        "DATABASE_URL": f"postgresql+psycopg://fixsnap:{'p' * 32}@db/fixsnap_staging",
        "STORAGE_BACKEND": "local",
        "STORAGE_LOCAL_ROOT": str(tmp_path),
    }
    monkeypatch.delenv("TEST_DATABASE_URL", raising=False)
    for name, value in values.items():
        monkeypatch.setenv(name, value)


def test_closed_staging_validation_and_hosts(staging_env):
    validate_deployment(DeploymentSettings())
    with TestClient(create_app(), base_url="https://fixsnap.staging.test") as client:
        assert client.get("/api/v1/health").status_code == 200
        assert client.get("/api/v1/health", headers={"Host": "invalid.test"}).status_code == 400


@pytest.mark.parametrize(("name", "value"), [
    ("AUTH_ALLOW_FAKE_OTP_IN_PRODUCTION", "false"),
    ("AUTH_ENV", "development"),
    ("AUTH_ENV", "disabled"),
    ("DATABASE_URL", "postgresql+psycopg://fixsnap:secret@db/fixsnap_test"),
    ("DATABASE_URL", "postgresql+psycopg://postgres:secret@db/fixsnap_staging"),
    ("TEST_DATABASE_URL", "postgresql+psycopg://fixsnap:secret@db/fixsnap_test"),
    ("INVITATION_CODE_HMAC_SECRET", "j" * 32),
    ("STORAGE_LOCAL_ROOT", "relative"),
    ("STORAGE_S3_ALLOW_INSECURE_LOOPBACK", "true"),
    ("STORAGE_IMAGE_MAX_BYTES", "20971520"),
])
def test_bad_staging_settings_stop_startup(staging_env, monkeypatch, name, value):
    monkeypatch.setenv(name, value)
    with pytest.raises(RuntimeError, match="конфигурация"):
        with TestClient(create_app()):
            pytest.fail("Некорректный стенд запустился")


def test_host_has_no_wildcard_or_url():
    for value in ("*", "https://example.test", "example.test:443", "bad host"):
        with pytest.raises(ValidationError):
            DeploymentSettings(host=value)


def test_staging_readiness_requires_expected_schema(staging_env):
    from unittest.mock import Mock

    from app.db.schema import expected_head
    from app.db.session import get_db

    app = create_app()
    db = Mock()
    app.dependency_overrides[get_db] = lambda: db
    with TestClient(app, base_url="https://fixsnap.staging.test") as client:
        for versions in ([], ["0007_maintenance"], ["0011_notifications", "unexpected"]):
            db.scalars.return_value = versions
            assert client.get("/api/v1/ready").status_code == 503
        db.scalars.return_value = [expected_head(DeploymentSettings().alembic_config)]
        assert client.get("/api/v1/ready").status_code == 200
