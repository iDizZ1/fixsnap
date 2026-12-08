"""Схемы карточки квартиры. Договорные данные выдаются отдельным API."""

from datetime import datetime
from decimal import Decimal
from functools import lru_cache
from typing import Annotated
from unicodedata import category
from uuid import UUID
from zoneinfo import available_timezones

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator

City = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]
Address = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)]
Timezone = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=128)]
Area = Annotated[Decimal, Field(gt=0, max_digits=8, decimal_places=2, allow_inf_nan=False)]
RoomCount = Annotated[int, Field(strict=True, ge=0, le=32767)]


@lru_cache(maxsize=1)
def _iana_timezones() -> frozenset[str]:
    # tzdata обеспечивает ту же проверку и на Windows без системной базы зон.
    return frozenset(available_timezones() - {"localtime", "posixrules"})


def _validate_text(value: str) -> str:
    # PostgreSQL не принимает NUL; карточка содержит однострочные текстовые поля.
    if any(category(char) in {"Cc", "Cs"} for char in value):
        raise ValueError("Управляющие символы недопустимы")
    return value


def _validate_timezone(value: str) -> str:
    if value not in _iana_timezones():
        raise ValueError("Укажите существующий часовой пояс IANA")
    return value


class PropertyCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    city: City
    address_line: Address
    timezone: Timezone
    area_m2: Area | None = None
    residential_room_count: RoomCount | None = None

    @field_validator("city", "address_line")
    @classmethod
    def validate_text(cls, value: str) -> str:
        return _validate_text(value)

    @field_validator("timezone")
    @classmethod
    def validate_timezone(cls, value: str) -> str:
        return _validate_timezone(value)


class PropertyUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    city: City | None = None
    address_line: Address | None = None
    timezone: Timezone | None = None
    area_m2: Area | None = None
    residential_room_count: RoomCount | None = None

    @field_validator("city", "address_line", "timezone")
    @classmethod
    def validate_required_fields(cls, value: str | None) -> str:
        # Валидатор вызывается только для переданных полей. Пропуск != null.
        if value is None:
            raise ValueError("Поле нельзя обнулить")
        return _validate_text(value)

    @field_validator("timezone")
    @classmethod
    def validate_timezone(cls, value: str) -> str:
        return _validate_timezone(value)


class PropertySummary(BaseModel):
    id: UUID
    city: str
    address_line: str
    timezone: str
    area_m2: Decimal | None
    residential_room_count: int | None
    can_edit: bool


class PropertyDetails(PropertySummary):
    created_at: datetime
    updated_at: datetime


class PropertyList(BaseModel):
    items: list[PropertySummary]
    total: int
    limit: int
    offset: int


class PropertyCreated(BaseModel):
    property_id: UUID
    contract_id: UUID
    inventory_id: UUID
    inventory_revision: int
    property: PropertyDetails


class _ErrorBody(BaseModel):
    code: str
    message: str
    details: dict[str, object]


class PropertyApiError(BaseModel):
    """Документирует общий формат ошибок core, не заменяя его обработчики."""

    error: _ErrorBody
