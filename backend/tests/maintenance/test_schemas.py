from uuid import uuid4

import pytest
from pydantic import ValidationError

from app.modules.maintenance import schemas as dto


@pytest.mark.parametrize("value", [True, "1", 0, -1, 2**63])
def test_version(value):
    with pytest.raises(ValidationError):
        dto.Command(expected_version=value)
    assert dto.Command(expected_version=2**63 - 1)


@pytest.mark.parametrize("fields", [
    {}, {"description": None}, {"description": "  "}, {"description": "a" * 2001},
    {"is_urgent": None}, {"is_urgent": 1}, {"status": "OPEN"}, {"description": "a\x00b"},
    {"reported_condition": "UNKNOWN"}, {"inventory_item_id": uuid4()},
])
def test_invalid_patch(fields):
    with pytest.raises(ValidationError):
        dto.UpdateDraft(expected_version=1, **fields)


def test_patch_and_creation():
    patch = dto.UpdateDraft(expected_version=1, reported_condition=None)
    assert patch.model_fields_set == {"expected_version", "reported_condition"}
    draft = dto.CreateDraft(inventory_item_id=uuid4(), description="  " + "д" * 2000)
    assert not draft.is_urgent and len(draft.description) == 2000
    with pytest.raises(ValidationError):
        dto.CreateDraft(inventory_item_id="x", description="поломка")


@pytest.mark.parametrize("fields", [{"offset": -1}, {"limit": 0}, {"limit": 101}, {"a": 2}])
def test_pagination(fields):
    with pytest.raises(ValidationError):
        dto.Filters(**fields)


def test_result_requires_work():
    with pytest.raises(ValidationError):
        dto.Resolve(expected_version=1, result_kind="RECORDED_ONLY",
                    result_condition="GOOD", resolution_text="Готово")
