from datetime import date, datetime

import pytest
from pydantic import ValidationError

from app.modules.contracts.schemas import ContractCreate, ContractUpdate


@pytest.mark.parametrize("data", [
    {},
    {"starts_on": "2026-12-10"},
    {"ends_on": "2027-12-10"},
    {"starts_on": "2026-12-10", "ends_on": "2027-12-10"},
    {"starts_on": None, "ends_on": None, "deposit_minor": None},
    {"deposit_minor": 0},
    {"deposit_minor": 3_000_000},
    {"deposit_minor": 9_223_372_036_854_775_807},
])
def test_valid_terms(data):
    assert ContractCreate.model_validate(data).currency == "RUB"
    assert ContractUpdate.model_validate(data).model_dump(exclude_unset=True, mode="json") == data


@pytest.mark.parametrize("value", [-1, 1.5, True, False, "100", 1.0, 2**63])
@pytest.mark.parametrize("schema", [ContractCreate, ContractUpdate])
def test_invalid_deposit(schema, value):
    with pytest.raises(ValidationError):
        schema(deposit_minor=value)


@pytest.mark.parametrize("value", [
    "2026-02-30", "2026-1-2", "2026-12-08T00:00:00", "20261208", 0, True,
    datetime(2026, 12, 8),
])
def test_invalid_date(value):
    with pytest.raises(ValidationError):
        ContractCreate(starts_on=value)


@pytest.mark.parametrize("schema", [ContractCreate, ContractUpdate])
@pytest.mark.parametrize("end", ["2026-12-09", "2026-12-10"])
def test_date_order(schema, end):
    with pytest.raises(ValidationError):
        schema(starts_on="2026-12-10", ends_on=end)


@pytest.mark.parametrize("field", [
    "id", "property_id", "created_by_user_id", "manager_user_id", "role",
    "lifecycle_status", "archived_at", "inventory_revision", "participants",
])
@pytest.mark.parametrize("schema", [ContractCreate, ContractUpdate])
def test_server_fields_are_not_writable(schema, field):
    with pytest.raises(ValidationError):
        schema.model_validate({field: None})


def test_currency_is_fixed():
    assert ContractCreate(currency="RUB").currency == "RUB"
    with pytest.raises(ValidationError):
        ContractCreate(currency="USD")
    with pytest.raises(ValidationError):
        ContractUpdate.model_validate({"currency": "RUB"})


def test_patch_distinguishes_omission_and_null():
    assert ContractUpdate().model_dump(exclude_unset=True) == {}
    assert ContractUpdate(starts_on=None).model_dump(exclude_unset=True) == {"starts_on": None}
    assert ContractUpdate(ends_on=date(2027, 12, 10)).ends_on == date(2027, 12, 10)
