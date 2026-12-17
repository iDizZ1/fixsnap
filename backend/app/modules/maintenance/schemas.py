"""Контракт заявок. Версия принадлежит только заявке."""

from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import (
    AfterValidator,
    BaseModel,
    ConfigDict,
    Field,
    StrictBool,
    StringConstraints,
    field_validator,
    model_validator,
)

from app.modules.inventory.enums import ItemCondition
from app.modules.inventory.schemas import Revision, _description
from app.modules.maintenance.config import get_maintenance_settings
from app.modules.maintenance.enums import (
    Action,
    EventType,
    MaintenanceStatus,
    ObservationKind,
    OwnerResponse,
    Phase,
    RepairOption,
    ResultKind,
)
from app.modules.media.enums import PhotoSource


def _comment(value: str) -> str:
    if len(value) > get_maintenance_settings().max_comment_length:
        raise ValueError("Комментарий слишком длинный")
    return value


Text = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000),
    AfterValidator(_description),
]
Comment = Annotated[Text, AfterValidator(_comment)]


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid")


class CreateDraft(Input):
    inventory_item_id: UUID
    description: Text
    reported_condition: ItemCondition | None = None
    is_urgent: StrictBool = False


class Command(Input):
    expected_version: Revision


class UpdateDraft(Command):
    description: Text | None = None
    reported_condition: ItemCondition | None = None
    is_urgent: StrictBool | None = None

    @field_validator("description", "is_urgent")
    @classmethod
    def non_null(cls, value):
        if value is None:
            raise ValueError("Поле нельзя очистить")
        return value

    @model_validator(mode="after")
    def not_empty(self):
        if not self.model_fields_set - {"expected_version"}:
            raise ValueError("Не указаны изменения")
        return self


class ChooseOption(Command):
    repair_option: RepairOption


class Respond(Command):
    owner_response: OwnerResponse
    comment: Comment


class AddComment(Command):
    comment: Comment


class Resolve(Command):
    result_kind: Literal[
        ResultKind.REPAIRED, ResultKind.PARTIALLY_REPAIRED, ResultKind.NOT_REPAIRED,
    ]
    result_condition: ItemCondition
    resolution_text: Text


class Close(Command):
    comment: Comment | None = None


class Pagination(Input):
    limit: int = Field(default=20, ge=1, le=100)
    offset: int = Field(default=0, ge=0, le=9223372036854775807)


class Filters(Pagination):
    status: MaintenanceStatus | None = None
    inventory_item_id: UUID | None = None
    is_urgent: bool | None = None


class Page[T](Pagination):
    items: list[T]
    total: int


class Photo(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    phase: Phase
    uploaded_by_user_id: UUID
    content_type: str
    size_bytes: int
    sha256: str
    width: int
    height: int
    source: PhotoSource
    captured_at: datetime | None
    received_at: datetime
    angle_key: str | None


class UploadResult(BaseModel):
    request_id: UUID
    request_version: Revision
    photo: Photo


class ItemContext(BaseModel):
    contract_id: UUID
    inventory_item_id: UUID
    inventory_room_id: UUID
    move_in_revision_id: UUID
    item_name: str
    room_name: str
    original_condition: ItemCondition | None


class Summary(ItemContext):
    id: UUID
    created_by_user_id: UUID
    description: str
    reported_condition: ItemCondition | None
    is_urgent: bool
    status: MaintenanceStatus
    repair_option: RepairOption | None
    owner_response: OwnerResponse | None
    result_kind: ResultKind | None
    result_condition: ItemCondition | None
    resolution_text: str | None
    resolved_by_user_id: UUID | None
    closed_by_user_id: UUID | None
    version: Revision
    before_photo_count: int
    after_photo_count: int
    allowed_actions: list[Action]
    repair_options: list[RepairOption]
    owner_responses: list[OwnerResponse]
    submitted_at: datetime | None
    resolved_at: datetime | None
    closed_at: datetime | None
    cancelled_at: datetime | None
    created_at: datetime
    updated_at: datetime


class Details(Summary):
    photos: list[Photo]


class Event(BaseModel):
    id: UUID
    request_id: UUID
    inventory_item_id: UUID
    actor_id: UUID
    request_version: Revision
    event_type: EventType
    from_status: MaintenanceStatus | None
    to_status: MaintenanceStatus
    comment: str | None
    payload: dict
    created_at: datetime


class Observation(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    inventory_item_id: UUID
    id: UUID
    maintenance_request_id: UUID | None
    event_id: UUID | None
    inspection_id: UUID | None
    inspection_event_id: UUID | None
    move_out_revision_id: UUID | None = None
    reported_by_user_id: UUID
    kind: ObservationKind
    condition: ItemCondition | None
    note: str
    observed_at: datetime


class ItemHistory(ItemContext, Page[Observation]):
    pass
