from io import BytesIO
from unittest.mock import Mock

import pytest
from pydantic import ValidationError

from app.modules.documents.config import DocumentSettings
from app.modules.documents.exceptions import GenerationError
from app.modules.documents.storage import verified_copy


def test_rejects_invalid_lease():
    with pytest.raises(ValidationError):
        DocumentSettings(heartbeat_seconds=30, lease_seconds=20)


def test_corrupt_stream_is_closed():
    storage = Mock()
    source = storage.open.return_value = BytesIO(b"test")
    with pytest.raises(GenerationError):
        verified_copy(storage, "key", 4, "0" * 64, 100)
    assert source.closed
