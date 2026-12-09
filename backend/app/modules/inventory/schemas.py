"""Схемы исходной описи и команд с ожидаемой ревизией."""

from datetime import datetime
from typing import Annotated
from unicodedata import category
from uuid import UUID

from pydantic import (
    AfterValidator,
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    field_validator,
    model_validator,
)

from app.modules.inventory.enums import InventoryStatus, ItemCondition

MAX_REVISION = 9_223_372_036_854_775_807
MAX_SORT_ORDER = 2_147_483_647
Revision = Annotated[int, Field(strict=True, ge=1, le=MAX_REVISION)]
SortOrder = Annotated[int, Field(strict=True, ge=0, le=MAX_SORT_ORDER)]


def _single_line(value: str) -> str:
    if any(category(char) in {"Cc", "Cs"} for char in value):
        raise ValueError("Управляющие символы недопустимы")
    return value


def _description(value: str) -> str:
    if any(category(char) in {"Cc", "Cs"} and char not in "\r\n\t" for char in value):
        raise ValueError("Управляющие символы недопустимы")
    return value


Name = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200),
    AfterValidator(_single_line),
]
Label = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100),
    AfterValidator(_single_line),
]
Description = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=4000),
    AfterValidator(_description),
]


class InventoryCommand(BaseModel):
    model_config = ConfigDict(extra="forbid")

    expected_revision: Revision


class RoomCreate(InventoryCommand):
    name: Name
    kind: Label | None = None
    sort_order: SortOrder = 0


class _PartialUpdate(InventoryCommand):
    @model_validator(mode="after")
    def require_changes(self) -> "_PartialUpdate":
        if not self.model_fields_set - {"expected_revision"}:
            raise ValueError("Передайте хотя бы одно изменяемое поле")
        return self


class RoomUpdate(_PartialUpdate):
    name: Name | None = None
    kind: Label | None = None
    sort_order: SortOrder | None = None

    @field_validator("name", "sort_order")
    @classmethod
    def reject_null(cls, value):
        # Пропущенное поле сохраняется; явный null для обязательного поля запрещён.
        if value is None:
            raise ValueError("Поле нельзя обнулить")
        return value


class ItemCreate(InventoryCommand):
    name: Name
    category: Label | None = None
    condition: ItemCondition | None = None
    description: Description | None = None
    sort_order: SortOrder = 0


class ItemUpdate(_PartialUpdate):
    name: Name | None = None
    category: Label | None = None
    condition: ItemCondition | None = None
    description: Description | None = None
    sort_order: SortOrder | None = None

    @field_validator("name", "sort_order")
    @classmethod
    def reject_null(cls, value):
        if value is None:
            raise ValueError("Поле нельзя обнулить")
        return value


class OrderUpdate(InventoryCommand):
    ordered_ids: list[UUID]

    @field_validator("ordered_ids")
    @classmethod
    def unique_ids(cls, value: list[UUID]) -> list[UUID]:
        if len(set(value)) != len(value):
            raise ValueError("Идентификаторы не должны повторяться")
        return value


class ItemDetails(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    inventory_id: UUID
    room_id: UUID
    name: str
    category: str | None
    condition: ItemCondition | None
    description: str | None
    sort_order: int
    created_by_user_id: UUID
    created_at: datetime
    updated_at: datetime


class RoomSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    inventory_id: UUID
    name: str
    kind: str | None
    sort_order: int
    created_by_user_id: UUID
    created_at: datetime
    updated_at: datetime


class RoomDetails(RoomSummary):
    items: list[ItemDetails]


class InventoryDetails(BaseModel):
    id: UUID
    contract_id: UUID
    status: InventoryStatus
    revision: int
    locked_at: datetime | None
    created_at: datetime
    updated_at: datetime
    can_edit: bool
    rooms: list[RoomDetails]


class RevisionResult(BaseModel):
    inventory_revision: int


class RoomResult(RevisionResult):
    room: RoomDetails


class ItemResult(RevisionResult):
    item: ItemDetails


class _ErrorBody(BaseModel):
    code: str
    message: str
    details: dict[str, object]


class InventoryApiError(BaseModel):
    """Документирует общий формат ошибок, не заменяя его обработчики."""

    error: _ErrorBody
