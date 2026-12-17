from uuid import uuid4

import pytest
from pydantic import ValidationError

from app.modules.inspections import schemas as dto


@pytest.mark.parametrize("value", [True, 0, -1, 2**63, "1", 1.0])
def test_version(value):
    with pytest.raises(ValidationError):
        dto.Command(expected_version=value)


def test_duplicate_targets():
    room = uuid4()
    with pytest.raises(ValidationError):
        dto.Create(room_ids=[room, room])


@pytest.mark.parametrize("fields", [
    {"angle_key": "x"}, {"source": "GALLERY"}, {"longitude": "1"}, {"expected_revision": 2},
    {"captured_at": "2026-12-15"}, {"expected_version": "1.0"},
])
def test_capture(fields):
    data = dict(client_upload_id=uuid4(), source="CAMERA", expected_version="1")
    assert dto.Capture(**data).expected_version == 1
    with pytest.raises(ValidationError):
        dto.Capture(**(data | fields))
