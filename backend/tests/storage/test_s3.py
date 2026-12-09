import subprocess
import sys
import traceback
from base64 import b64encode
from hashlib import sha256
from io import BytesIO
from pathlib import Path

import boto3
import pytest
from botocore.exceptions import (
    CredentialRetrievalError,
    EndpointConnectionError,
    FlexibleChecksumError,
    ParamValidationError,
    ReadTimeoutError,
    UnknownParameterError,
)
from botocore.response import StreamingBody
from botocore.stub import ANY

from app.integrations.storage.config import StorageSettings
from app.integrations.storage.dependencies import build_storage_provider
from app.integrations.storage.exceptions import (
    EmptyFileError,
    FileTooLargeError,
    StorageAccessError,
    StorageObjectAlreadyExistsError,
    StorageObjectNotFoundError,
    StorageUnavailableError,
    StorageWriteOutcomeUnknownError,
)
from app.integrations.storage.local import LocalStorageProvider
from app.integrations.storage.s3 import S3StorageProvider
from tests.storage.helpers import CONTENT_TYPE, KEY, PAYLOAD, NonSeekable

BUCKET = "fixsnap-test"
CHECKSUM_SHA256 = b64encode(sha256(PAYLOAD).digest()).decode("ascii")


def test_select_provider(settings, s3_client):
    assert isinstance(build_storage_provider(settings), LocalStorageProvider)
    assert not settings.local_root.exists()
    s3 = StorageSettings(_env_file=None, backend="s3", s3_bucket=BUCKET)
    assert isinstance(build_storage_provider(s3, s3_client=s3_client), S3StorageProvider)


def test_import_does_not_create_client_or_directory(monkeypatch, tmp_path):
    root = tmp_path / "objects"
    monkeypatch.setenv("STORAGE_BACKEND", "s3")
    monkeypatch.setenv("STORAGE_LOCAL_ROOT", str(root))
    result = subprocess.run(
        [sys.executable, "-c", (
            "from unittest.mock import patch;"
            "client = patch('boto3.client', side_effect=AssertionError).start();"
            "import app.integrations.storage.dependencies;"
            "assert not client.called"
        )],
        cwd=Path(__file__).resolve().parents[2], capture_output=True, text=True, timeout=15,
    )
    assert result.returncode == 0, result.stderr
    assert not root.exists()


def test_s3_request_contract(s3_client, s3_stub):
    storage = S3StorageProvider(BUCKET, s3_client)
    raw = BytesIO(PAYLOAD)
    parameters = {"Bucket": BUCKET, "Key": KEY}
    s3_stub.add_response("put_object", {"ETag": '"ignored"'}, {
        **parameters, "Body": ANY, "ContentLength": len(PAYLOAD), "ContentType": CONTENT_TYPE,
        "IfNoneMatch": "*", "ChecksumSHA256": CHECKSUM_SHA256,
    })
    s3_stub.add_response("head_object", {"ContentLength": len(PAYLOAD)}, parameters)
    s3_stub.add_response("get_object", {"Body": StreamingBody(raw, len(PAYLOAD))}, parameters)
    s3_stub.add_response("delete_object", {}, parameters)
    s3_stub.add_client_error("delete_object", "NoSuchKey", http_status_code=404)
    s3_stub.add_client_error("head_object", "404", http_status_code=404)
    s3_stub.add_response("head_bucket", {}, {"Bucket": BUCKET})
    s3_stub.add_client_error("get_object", "NoSuchKey", http_status_code=404)

    source = NonSeekable(b"!" + PAYLOAD)
    source.read(1)
    stored = storage.put(KEY, source, content_type=CONTENT_TYPE, max_bytes=len(PAYLOAD))
    assert not source.closed
    assert stored.key == KEY
    assert stored.size_bytes == len(PAYLOAD)
    assert stored.content_type == CONTENT_TYPE
    assert stored.sha256 == sha256(PAYLOAD).hexdigest()
    assert storage.exists(KEY)
    with storage.open(KEY) as stream:
        assert stream.read(2) + stream.read() == PAYLOAD
    assert raw.closed
    storage.delete(KEY)
    storage.delete(KEY)
    assert not storage.exists(KEY)
    with pytest.raises(StorageObjectNotFoundError):
        storage.open(KEY)


@pytest.mark.parametrize(("status", "code", "expected"), [
    (409, "ConditionalRequestConflict", StorageWriteOutcomeUnknownError),
    (409, "409", StorageWriteOutcomeUnknownError),
    (400, "ConditionalRequestConflict", StorageWriteOutcomeUnknownError),
    (412, "412", StorageObjectAlreadyExistsError),
    (400, "PreconditionFailed", StorageObjectAlreadyExistsError),
    (412, "PreconditionFailed", StorageObjectAlreadyExistsError),
    (403, "AccessDenied", StorageAccessError),
    (500, "InternalError", StorageWriteOutcomeUnknownError),
    (501, "NotImplemented", StorageWriteOutcomeUnknownError),
])
def test_put_errors_are_typed_and_do_not_leak(s3_client, s3_stub, status, code, expected, caplog):
    marker = "sensitive endpoint or credentials"
    s3_stub.add_client_error("put_object", code, marker, http_status_code=status)
    storage = S3StorageProvider(BUCKET, s3_client)
    with pytest.raises(expected) as error:
        storage.put(KEY, BytesIO(PAYLOAD), content_type=CONTENT_TYPE, max_bytes=len(PAYLOAD))
    assert type(error.value) is expected
    assert marker not in str(error.value)
    assert marker not in "".join(traceback.format_exception(error.value))
    assert marker not in caplog.text
    assert PAYLOAD.decode() not in caplog.text


@pytest.mark.parametrize(("payload", "error"), [
    (b"", EmptyFileError), (b"1234", FileTooLargeError),
])
def test_empty_or_oversized_files_never_reach_s3(s3_client, s3_stub, payload, error):
    storage = S3StorageProvider(BUCKET, s3_client)
    with pytest.raises(error):
        storage.put(KEY, BytesIO(payload), content_type=CONTENT_TYPE, max_bytes=3)


def test_absent_bucket_does_not_count_as_absent_object(s3_client, s3_stub):
    s3_stub.add_client_error("head_object", "404", http_status_code=404)
    s3_stub.add_client_error("head_bucket", "404", http_status_code=404)
    with pytest.raises(StorageUnavailableError):
        S3StorageProvider(BUCKET, s3_client).exists(KEY)


@pytest.mark.parametrize("operation", ["exists", "open", "delete"])
def test_access_denied_is_not_object_absence(s3_client, s3_stub, operation):
    sdk_operation = {"exists": "head_object", "open": "get_object", "delete": "delete_object"}
    s3_stub.add_client_error(sdk_operation[operation], "AccessDenied", http_status_code=403)
    with pytest.raises(StorageAccessError):
        getattr(S3StorageProvider(BUCKET, s3_client), operation)(KEY)


@pytest.mark.parametrize("sdk_error", [EndpointConnectionError, ReadTimeoutError])
def test_network_failure_keeps_put_outcome_unknown(s3_client, monkeypatch, sdk_error):
    sent = []

    def interrupted(**kwargs):
        sent.append(kwargs["Body"])
        assert sent[0].read() == PAYLOAD
        raise sdk_error(endpoint_url="https://example.invalid/sensitive")

    monkeypatch.setattr(s3_client, "put_object", interrupted)
    storage = S3StorageProvider(BUCKET, s3_client)
    with pytest.raises(StorageWriteOutcomeUnknownError) as error:
        storage.put(KEY, BytesIO(PAYLOAD), content_type=CONTENT_TYPE, max_bytes=len(PAYLOAD))
    assert "sensitive" not in str(error.value)
    assert sent[0].closed


@pytest.mark.parametrize("operation", ["put", "exists", "open", "delete"])
@pytest.mark.parametrize(("kind", "expected"), [
    ("validation", StorageUnavailableError),
    ("unknown_parameter", StorageUnavailableError),
    ("credentials", StorageAccessError),
    ("checksum", StorageUnavailableError),
])
def test_other_sdk_errors_are_safe(s3_client, monkeypatch, operation, kind, expected, caplog):
    marker = "sensitive sdk details"
    errors = {
        "validation": ParamValidationError(report=marker),
        "unknown_parameter": UnknownParameterError(name=marker, operation="test", choices=[]),
        "credentials": CredentialRetrievalError(provider="test", error_msg=marker),
        "checksum": FlexibleChecksumError(error_msg=marker),
    }
    sdk_operation = {
        "put": "put_object", "exists": "head_object", "open": "get_object",
        "delete": "delete_object",
    }[operation]
    calls = []

    def fail(**kwargs):
        calls.append(kwargs)
        raise errors[kind]

    monkeypatch.setattr(s3_client, sdk_operation, fail)
    storage = S3StorageProvider(BUCKET, s3_client)
    if operation == "put" and kind == "checksum":
        expected = StorageWriteOutcomeUnknownError
    with pytest.raises(expected) as error:
        if operation == "put":
            with BytesIO(PAYLOAD) as source:
                storage.put(KEY, source, content_type=CONTENT_TYPE, max_bytes=len(PAYLOAD))
        else:
            getattr(storage, operation)(KEY)
    assert type(error.value) is expected
    assert len(calls) == 1
    if operation == "put":
        assert calls[0]["Body"].closed
    assert marker not in str(error.value)
    assert marker not in "".join(traceback.format_exception(error.value))
    assert marker not in caplog.text
    assert PAYLOAD.decode() not in caplog.text


def test_unexpected_programming_error_is_not_swallowed(s3_client, monkeypatch):
    def fail(**kwargs):
        raise TypeError("programming error")

    monkeypatch.setattr(s3_client, "head_object", fail)
    with pytest.raises(TypeError, match="programming error"):
        S3StorageProvider(BUCKET, s3_client).exists(KEY)


def test_incomplete_stream_is_safe_and_closed(s3_client, s3_stub):
    raw = BytesIO(PAYLOAD)
    s3_stub.add_response("get_object", {"Body": StreamingBody(raw, len(PAYLOAD) + 1)})
    with S3StorageProvider(BUCKET, s3_client).open(KEY) as stream:
        with pytest.raises(StorageUnavailableError):
            stream.read()
    assert raw.closed


def test_client_configuration_has_tls_timeouts_and_no_blind_retries(s3_client, monkeypatch):
    def make_client(service_name, **kwargs):
        assert service_name == "s3"
        assert kwargs["endpoint_url"] == "https://s3.example.invalid/"
        assert kwargs["region_name"] == "eu-central-1"
        assert "verify" not in kwargs
        assert "aws_access_key_id" not in kwargs
        assert kwargs["config"].connect_timeout == 3
        assert kwargs["config"].read_timeout == 20
        assert kwargs["config"].retries["total_max_attempts"] == 1
        assert kwargs["config"].s3["addressing_style"] == "path"
        return s3_client

    monkeypatch.setattr(boto3, "client", make_client)
    settings = StorageSettings(
        _env_file=None, backend="s3", s3_bucket=BUCKET, s3_region="eu-central-1",
        s3_endpoint_url="https://s3.example.invalid", s3_addressing_style="path",
        s3_connect_timeout_seconds=3, s3_read_timeout_seconds=20,
    )
    assert isinstance(build_storage_provider(settings), S3StorageProvider)
