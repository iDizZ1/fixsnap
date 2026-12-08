from decimal import Decimal
from uuid import uuid4

import pytest
from pydantic import ValidationError

from app.modules.properties.schemas import PropertyCreate, PropertyUpdate

VALID = {"city": "Москва", "address_line": "Тестовая, 1", "timezone": "Europe/Moscow"}


def test_create_normalizes_and_preserves_decimal_precision():
    body = PropertyCreate.model_validate(VALID | {
        "city": " Москва ", "address_line": " Тестовая, 1 ",
        "timezone": " Europe/Moscow ", "area_m2": "45.50", "residential_room_count": 0,
    })
    assert body.city == "Москва"
    assert body.address_line == "Тестовая, 1"
    assert body.timezone == "Europe/Moscow"
    assert body.area_m2 == Decimal("45.50")
    assert body.model_dump(mode="json")["area_m2"] == "45.50"
    assert body.residential_room_count == 0


def test_optional_fields_and_patch_distinguish_omission_from_null():
    created = PropertyCreate(**VALID)
    assert created.area_m2 is None and created.residential_room_count is None
    assert PropertyUpdate().model_dump(exclude_unset=True) == {}
    assert PropertyUpdate(area_m2=None, residential_room_count=None).model_dump(
        exclude_unset=True,
    ) == {"area_m2": None, "residential_room_count": None}


@pytest.mark.parametrize("field", ["city", "address_line", "timezone"])
def test_required_fields_cannot_be_omitted_at_creation_or_cleared(field):
    with pytest.raises(ValidationError):
        PropertyCreate.model_validate({key: value for key, value in VALID.items() if key != field})
    with pytest.raises(ValidationError):
        PropertyUpdate.model_validate({field: None})


@pytest.mark.parametrize(("field", "value"), [
    ("city", " "), ("city", "а" * 121), ("city", "Мос\x00ква"),
    ("address_line", "\t"), ("address_line", "а" * 501), ("address_line", "а\nб"),
    ("timezone", "Mars/Olympus"), ("timezone", "../UTC"), ("timezone", "localtime"),
    ("timezone", "UTC\x00"), ("area_m2", "0"), ("area_m2", "-1"),
    ("area_m2", "0.001"), ("area_m2", "1000000"), ("area_m2", "NaN"),
    ("area_m2", "Infinity"), ("area_m2", True), ("residential_room_count", -1),
    ("residential_room_count", 32768), ("residential_room_count", 1.5),
    ("residential_room_count", True), ("residential_room_count", "2"),
])
def test_create_and_update_reject_invalid_values(field, value):
    with pytest.raises(ValidationError):
        PropertyCreate.model_validate(VALID | {field: value})
    with pytest.raises(ValidationError):
        PropertyUpdate.model_validate({field: value})


@pytest.mark.parametrize("field", ["id", "manager_user_id", "created_by_user_id", "role", "status"])
def test_server_controlled_fields_are_rejected(field):
    with pytest.raises(ValidationError):
        PropertyCreate.model_validate(VALID | {field: str(uuid4())})
    with pytest.raises(ValidationError):
        PropertyUpdate.model_validate({field: str(uuid4())})


def test_database_boundaries_and_partial_patch():
    body = PropertyCreate.model_validate(VALID | {
        "area_m2": "999999.99", "residential_room_count": 32767,
    })
    assert body.area_m2 == Decimal("999999.99")
    assert body.residential_room_count == 32767
    assert PropertyUpdate(city=" Казань ").model_dump(exclude_unset=True) == {"city": "Казань"}
    assert PropertyUpdate(timezone="Asia/Yekaterinburg").timezone == "Asia/Yekaterinburg"
