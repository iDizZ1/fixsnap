from datetime import date, datetime
from decimal import Decimal
from typing import Annotated, Literal
from uuid import UUID

from pydantic import (
    AfterValidator,
    AwareDatetime,
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    field_validator,
    model_validator,
)

from app.modules.inspections.config import settings
from app.modules.inspections.enums import ComparisonStatus, FindingKind, InspectionStatus, TaskKind
from app.modules.inventory.enums import ItemCondition
from app.modules.inventory.schemas import Revision, _single_line
from app.modules.media.schemas import PhotoMetadata, UploadFields

Text = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000),
    AfterValidator(_single_line),
]
Reason = Annotated[Text, Field(max_length=500)]


def unique(values):
    if len(values) != len(set(values)):
        raise ValueError("Повтор идентификатора")
    return values


Ids = Annotated[list[UUID], Field(min_length=1), AfterValidator(unique)]


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Create(Input):
    room_ids: Ids
    due_on: date | None = None
    comment: Text | None = None

    @field_validator("due_on", mode="before")
    @classmethod
    def calendar(cls, value):
        if value is None or type(value) is date:
            return value
        if not isinstance(value, str) or len(value) != 10:
            raise ValueError("Ожидается календарная дата")
        return date.fromisoformat(value)


class Command(Input):
    expected_version: Revision


class Cancel(Command):
    reason: Reason


class Retake(Cancel):
    task_ids: Ids


class Finding(Input):
    kind: FindingKind
    description: Text
    maintenance_observation_id: UUID | None = None

    @model_validator(mode="after")
    def link(self):
        if (self.kind == FindingKind.PREVIOUSLY_RESOLVED) != (
            self.maintenance_observation_id is not None
        ):
            raise ValueError("Проверьте ссылку на результат ремонта")
        return self


class Assessment(Command):
    photo_id: UUID
    comparison_status: ComparisonStatus
    note: Text | None = None
    findings: list[Finding]

    @model_validator(mode="after")
    def check(self):
        status = self.comparison_status
        if status == "PENDING" or (status == "CHANGES_FOUND") != bool(self.findings):
            raise ValueError("Оценка не соответствует замечаниям")
        if status in ("NOT_COMPARABLE", "CURRENT_ONLY") and not self.note:
            raise ValueError("Требуется пояснение")
        if len(self.findings) > settings().max_findings_per_task:
            raise ValueError("Слишком много замечаний")
        return self


class Observation(Input):
    item_id: UUID
    condition: ItemCondition
    note: Text
    photo_ids: Ids


class Complete(Command):
    observations: list[Observation] = Field(default_factory=list)

    @model_validator(mode="after")
    def distinct(self):
        unique([item.item_id for item in self.observations])
        unique([photo for item in self.observations for photo in item.photo_ids])
        return self


class Page(Input):
    limit: int = Field(default=20, ge=1, le=100)
    offset: int = Field(default=0, ge=0, le=2**63 - 1)


class Filters(Page):
    status: InspectionStatus | None = None


class Tasks(Page):
    room_id: UUID | None = None


class Capture(Command):
    client_upload_id: UUID
    source: Literal["CAMERA"]
    captured_at: AwareDatetime | None = None
    latitude: Decimal | None = None
    longitude: Decimal | None = None

    @model_validator(mode="before")
    @classmethod
    def metadata(cls, data):
        if isinstance(data, dict) and "expected_version" in data:
            values = dict(data)
            if "angle_key" in values or "expected_revision" in values:
                raise ValueError("Ракурс определяет сервер")
            values["expected_revision"] = values.pop("expected_version")
            validated = UploadFields.model_validate(values)
            return dict(data, expected_version=validated.expected_revision,
                        latitude=validated.latitude, longitude=validated.longitude,
                        captured_at=validated.captured_at)
        return data


class Photo(PhotoMetadata):
    content_path: str


class UploadResult(BaseModel):
    inspection_id: UUID
    task_id: UUID
    inspection_version: int
    photo: Photo


class Card(BaseModel):
    id: UUID
    inspection_id: UUID
    inspection_version: int
    version: int
    contract_id: UUID
    inventory_id: UUID
    move_in_revision_id: UUID
    move_in_sha256: str
    requested_by_user_id: UUID
    assigned_to_user_id: UUID
    status: InspectionStatus
    due_on: date
    deadline_timezone: str
    is_overdue: bool
    submitted_late: bool | None
    comment: str | None
    rooms: list[dict]
    progress: dict
    submission_number: int
    requested_at: datetime
    started_at: datetime | None
    submitted_at: datetime | None
    completed_at: datetime | None
    cancelled_at: datetime | None
    cancel_reason: str | None
    last_retake_reason: str | None
    report_sha256: str | None
    allowed_actions: list[str]
    events: list[dict]


class CardPage(Page):
    total: int
    items: list[Card]


class Task(BaseModel):
    task_id: UUID
    inspection_room_id: UUID
    room_id: UUID
    item_id: UUID | None
    kind: TaskKind
    sort_order: int
    target_snapshot: dict
    angle_key: str | None
    baseline_photo: dict | None
    current_photo: Photo | None
    capture_required: bool
    comparison_status: ComparisonStatus
    allowed_actions: list[str]
    note: str | None = None
    assessed_at: datetime | None = None
    assessed_by_user_id: UUID | None = None
    sealed_at: datetime | None = None
    findings: list[dict]
    repairs: list[dict]


class TaskDetails(Task):
    inspection_id: UUID
    inspection_version: int
    history: list[dict]


class TaskPage(Page):
    inspection_id: UUID
    inspection_version: int
    total: int
    items: list[Task]
    progress: dict


class Report(BaseModel):
    report_snapshot: dict
    report_sha256: str


class Deleted(BaseModel):
    inspection_id: UUID
    inspection_version: int
    task_id: UUID
    id: UUID
