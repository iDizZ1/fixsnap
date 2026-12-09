import boto3
import pytest
from botocore.stub import Stubber

from app.integrations.storage.config import StorageSettings
from app.integrations.storage.local import LocalStorageProvider

BUCKET = "fixsnap-test"


@pytest.fixture
def settings(tmp_path):
    return StorageSettings(_env_file=None, backend="local", local_root=tmp_path / "objects")


@pytest.fixture
def local(settings):
    return LocalStorageProvider(settings.local_root)


@pytest.fixture
def s3_client():
    return boto3.client(
        "s3", region_name="us-east-1",
        aws_access_key_id="test-key", aws_secret_access_key="test-secret",
    )


@pytest.fixture
def s3_stub(s3_client):
    with Stubber(s3_client) as stub:
        yield stub
        stub.assert_no_pending_responses()
