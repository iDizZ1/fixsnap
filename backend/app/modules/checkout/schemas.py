from datetime import date
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, Field, model_validator

from app.modules.inspections.schemas import Ids, Input, Page, Text
from app.modules.inventory.enums import ItemCondition
from app.modules.inventory.schemas import MAX_REVISION, Revision
from app.modules.media.schemas import CommonUploadFields

Money = Annotated[int, Field(strict=True, ge=0, le=MAX_REVISION)]
Category = Literal["DAMAGE", "WEAR", "PREVIOUSLY_RESOLVED", "FALSE_POSITIVE"]


class Start(Input):
    expected_version: Money


class Schedule(Start):
    planned_checkout_on: date
    reason: Text

    @model_validator(mode="before")
    @classmethod
    def calendar(cls, data):
        if isinstance(data, dict) and "planned_checkout_on" in data:
            value = data["planned_checkout_on"]
            if type(value) is not date and (not isinstance(value, str) or len(value) != 10):
                raise ValueError("Нужна календарная дата")
        return data


class Command(Input):
    expected_version: Revision


class Reason(Command):
    reason: Text


class Retake(Reason):
    task_ids: Ids


class Finding(Command):
    description: Text
    observed_condition: ItemCondition | None = None


class History(Input):
    kind: Literal["REPAIR_RESULT"]
    id: UUID


def validate_position(category, amount, ref):
    if category != "DAMAGE" and amount != 0:
        raise ValueError("Удержание возможно только за ущерб")
    if (category == "PREVIOUSLY_RESOLVED") != bool(ref):
        raise ValueError("Проверьте ссылку на ремонт")


class Proposal(Command):
    classification: Category
    deduction_minor: Money
    comment: Text
    history_ref: History | None = None
    change_reason: Text | None = None

    @model_validator(mode="after")
    def check(self):
        validate_position(self.classification, self.deduction_minor, self.history_ref)
        return self


class Response(Command):
    proposal_event_id: UUID
    decision: Literal["AGREE", "DISPUTE"]
    classification: Category | None = None
    proposed_minor: Money | None = None
    comment: Text | None = None
    history_ref: History | None = None

    @model_validator(mode="after")
    def check(self):
        if self.decision == "AGREE":
            if self.model_fields_set & {"classification", "proposed_minor", "history_ref"}:
                raise ValueError("Согласие относится к предложению целиком")
        else:
            if not self.comment or not self.classification or self.proposed_minor is None:
                raise ValueError("Укажите позицию по спору")
            validate_position(self.classification, self.proposed_minor, self.history_ref)
        return self


class Review(Command):
    result: Literal["NO_CHANGE", "CHANGES_REVIEWED", "CURRENT_ONLY", "NOT_COMPARABLE"]
    comment: Text | None = None

    @model_validator(mode="after")
    def check(self):
        if self.result in ("CURRENT_ONLY", "NOT_COMPARABLE") and not self.comment:
            raise ValueError("Поясните ограничение сравнения")
        return self


class Evidence(CommonUploadFields):
    expected_version: Revision
    capture_note: Text | None = None

    @model_validator(mode="before")
    @classmethod
    def version(cls, data):
        if isinstance(data, dict):
            value = data.get("expected_version")
            if isinstance(value, str) and value.isascii() and value.isdigit() and len(value) <= 19:
                return dict(data, expected_version=int(value))
        return data


class Capture(Evidence):
    source: Literal["CAMERA"]
    capture_kind: Literal["REPEAT", "CONTEXT"]

    @model_validator(mode="after")
    def check(self):
        if self.capture_kind == "CONTEXT" and not self.capture_note:
            raise ValueError("Поясните причину съёмки окружения")
        return self



class Summary(BaseModel):
    checkout_version: int
    ready_for_signature: bool
    blocking_reasons: list[str]
    has_disagreements: bool
    progress: dict[str, int]


class Card(Summary):
    contract_id: UUID
    lifecycle_status: str
    checkout: dict | None
    original_ends_on: date
    planned_checkout_on: date
    timezone: str
    local_today: date
    available_from: date
    can_start: bool
    my_role: str
    allowed_actions: list[str]
    move_out_revision_id: UUID | None
    move_out_state: str | None
    frozen: bool


class Decision(Card):
    finding: dict


class Deposit(Summary):
    currency: Literal["RUB"]
    deposit_minor: int
    owner_claim_minor: int
    agreed_claim_minor: int
    pending_claim_minor: int
    disputed_claim_minor: int
    applied_deduction_minor: int
    refund_minor: int
    agreed_excess_minor: int
    is_final: bool


class Task(BaseModel):
    id: UUID
    checkout_id: UUID
    room_id: UUID
    item_id: UUID | None
    sort_order: int
    kind: Literal["REFERENCE", "NO_BASELINE"]
    reference_photo: dict | None
    target_snapshot: dict
    capture_generation: int
    owner_review: dict | None
    tenant_review: dict | None
    has_photo: bool
    photo: dict | None
    findings: list[dict]
    history: list[dict]
    inspections: list[dict]
    generations: list[dict]
    allowed_actions: list[str]


class TaskDetails(Task):
    checkout_version: int


class TaskPage(Summary, Page):
    items: list[Task]
    total: int


class EventPage(Page):
    checkout_version: int
    items: list[dict]
    total: int


class Deleted(BaseModel):
    id: UUID
    checkout_version: int


class UploadResult(BaseModel):
    photo: dict
    checkout_version: int
