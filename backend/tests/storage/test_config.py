import pytest
from pydantic import ValidationError

from app.integrations.storage.base import validate_key
from app.integrations.storage.config import StorageSettings
from app.integrations.storage.exceptions import InvalidStorageKeyError


@pytest.mark.parametrize("options", [
    {"backend": "unknown"},
    {"backend": "local"},
    {"backend": "s3"},
    {"backend": "s3", "s3_bucket": " "},
    {"backend": "s3", "s3_bucket": "test", "image_max_bytes": 0},
    {"backend": "s3", "s3_bucket": "test", "image_max_width": -1},
    {"backend": "s3", "s3_bucket": "test", "image_max_height": 0},
    {"backend": "s3", "s3_bucket": "test", "image_max_pixels": -1},
    {"backend": "s3", "s3_bucket": "test", "s3_read_timeout_seconds": -1},
    {"backend": "s3", "s3_bucket": "test", "s3_endpoint_url": "http://localhost:9000"},
    {"backend": "s3", "s3_bucket": "test", "s3_endpoint_url": "http://remote.test:9000",
     "s3_allow_insecure_loopback": True},
    {"backend": "s3", "s3_bucket": "test", "s3_endpoint_url": "https://s3.test/?key=secret"},
])
def test_bad_configuration(options):
    with pytest.raises(ValidationError) as error:
        StorageSettings(_env_file=None, **options)
    assert "key=secret" not in str(error.value)


def test_allow_http_only_for_explicit_loopback():
    settings = StorageSettings(
        _env_file=None, backend="s3", s3_bucket="test",
        s3_endpoint_url="http://127.0.0.1:9000", s3_allow_insecure_loopback=True,
    )
    assert settings.s3_endpoint_url.host == "127.0.0.1"


@pytest.mark.parametrize("key", [
    "", "/foo.jpg", "../outside.jpg", "images/../outside.jpg", "images//foo.jpg",
    "images/./foo.jpg", "a\\outside.jpg", "c:/foo.jpg", "a/%2e%2e.jpg",
    "images/a\n.jpg", "images/a b.jpg", "images/фото.jpg", "images/con.jpg",
    "aux/test.jpg", "a" * 201 + ".jpg",
])
def test_reject_unsafe_keys(key):
    with pytest.raises(InvalidStorageKeyError):
        validate_key(key)


def test_accept_document_key():
    assert validate_key("documents/32b91f.pdf") == ("documents", "32b91f.pdf")
