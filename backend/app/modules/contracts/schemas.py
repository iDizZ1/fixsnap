"""Схемы условий договора и его представлений для клиента."""

import re
from datetime import date, datetime
from enum import StrEnum
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.modules.contracts.enums import ContractRole, ContractStatus
from app.modules.contracts.permissions import ContractPermission
from app.modules.inventory.enums import InventoryStatus
from app.modules.properties.schemas import PropertySummary

# PostgreSQL BIGINT: не допускаем переполнение, дробные значения и bool.
DepositMinor = Annotated[int, Field(strict=True, ge=0, le=9_223_372_036_854_775_807)]
_DATE_PATTERN = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")


class ContractTerms(BaseModel):
    model_config = ConfigDict(extra="forbid")

    starts_on: date | None = None
    ends_on: date | None = None
    deposit_minor: DepositMinor | None = None

    @field_validator("starts_on", "ends_on", mode="before")
    @classmethod
    def validate_date(cls, value: object) -> object:
        if value is None or type(value) is date:
            return value
        if isinstance(value, str) and _DATE_PATTERN.fullmatch(value):
            return value
        raise ValueError("Укажите дату в формате YYYY-MM-DD")

    @model_validator(mode="after")
    def validate_date_order(self) -> "ContractTerms":
        if self.starts_on is not None and self.ends_on is not None:
            if self.ends_on <= self.starts_on:
                raise ValueError("Дата выезда должна быть позже даты заезда")
        return self


class ContractCreate(ContractTerms):
    currency: Literal["RUB"] = "RUB"


class ContractUpdate(ContractTerms):
    """PATCH: пропущенное поле сохраняется, null очищает условие черновика."""


class ContractDisplayStatus(StrEnum):
    DRAFT_INVENTORY = "DRAFT_INVENTORY"
    NO_TENANT = "NO_TENANT"
    UNDER_REVIEW = "UNDER_REVIEW"
    READY_FOR_REVIEW = "READY_FOR_REVIEW"
    HAS_DISPUTES = "HAS_DISPUTES"
    READY_FOR_SIGNATURE = "READY_FOR_SIGNATURE"
    ACTIVE = "ACTIVE"
    CHECKOUT_WINDOW = "CHECKOUT_WINDOW"
    ARCHIVED = "ARCHIVED"
    CANCELLED = "CANCELLED"


class ParticipantDetails(BaseModel):
    user_id: UUID
    role: ContractRole
    full_name: str | None
    joined_at: datetime


class ContractSummary(BaseModel):
    id: UUID
    property_id: UUID
    property: PropertySummary
    starts_on: date | None
    ends_on: date | None
    deposit_minor: int | None
    currency: Literal["RUB"]
    lifecycle_status: ContractStatus
    display_status: ContractDisplayStatus
    my_role: ContractRole
    inventory_id: UUID | None
    inventory_status: InventoryStatus | None
    inventory_revision: int | None
    allowed_actions: list[ContractPermission]
    created_at: datetime
    updated_at: datetime
    archived_at: datetime | None


class ContractDetails(ContractSummary):
    participants: list[ParticipantDetails]


class ContractCreated(BaseModel):
    property_id: UUID
    contract_id: UUID
    inventory_id: UUID
    inventory_revision: int
    contract: ContractDetails


class ContractList(BaseModel):
    items: list[ContractSummary]
    total: int
    limit: int
    offset: int


class ParticipantList(BaseModel):
    items: list[ParticipantDetails]


class _ErrorBody(BaseModel):
    code: str
    message: str
    details: dict[str, object]


class ContractApiError(BaseModel):
    """Схема документации общего формата ошибок core."""

    error: _ErrorBody
