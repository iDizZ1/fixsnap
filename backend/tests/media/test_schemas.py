from uuid import uuid4

import pytest
from pydantic import ValidationError

from app.modules.inventory.schemas import MAX_REVISION
from app.modules.media.enums import TargetKind
from app.modules.media.schemas import UploadFields


@pytest.fixture
def fields():
    return {"client_upload_id": str(uuid4()), "expected_revision": "1", "source": "CAMERA"}


@pytest.mark.parametrize("invalid", [
    {"client_upload_id": "invalid"},
    {"expected_version": "1"},
    {"phase": "BEFORE"},
    {"expected_revision": "0"},
    {"expected_revision": str(MAX_REVISION + 1)},
    {"expected_revision": "1.0"},
    {"source": "camera"},
    {"captured_at": "2026-12-10T09:00:00"},
    {"captured_at": "1796893200"},
    {"latitude": "90"},
    {"latitude": "91", "longitude": "30"},
    {"latitude": "1", "longitude": "181"},
    {"latitude": "NaN", "longitude": "30"},
    {"latitude": "0", "longitude": "Infinity"},
    {"angle_key": "x" * 65},
    {"angle_key": "x\x00y"},
    {"storage_key": "ignored.jpg"},
])
def test_upload_fields_reject_invalid_metadata(fields, invalid):
    with pytest.raises(ValidationError):
        UploadFields.model_validate(fields | invalid)


def test_fingerprint_normalizes_utc_and_exact_decimal_coordinates(fields):
    first = UploadFields.model_validate(fields | {
        "captured_at": "2026-12-10T09:00:00+03:00", "angle_key": " main ",
        "latitude": "90.00", "longitude": "-0.0",
    })
    second = UploadFields.model_validate(fields | {
        "captured_at": "2026-12-10T06:00:00Z", "angle_key": "main",
        "latitude": "9e1", "longitude": "0",
    })
    contract_id, target_id = uuid4(), uuid4()
    args = (contract_id, TargetKind.ROOM, target_id, "a" * 64)
    assert first.fingerprint(*args) == second.fingerprint(*args)
    assert first.fingerprint(*args) != second.model_copy(
        update={"expected_revision": 2},
    ).fingerprint(*args)
    assert first.fingerprint(*args) != first.fingerprint(
        contract_id, TargetKind.ITEM, target_id, "a" * 64,
    )
