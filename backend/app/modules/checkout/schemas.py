from datetime import date
from typing import Annotated, Literal
from uuid import UUID

from pydantic import Field, model_validator

from app.modules.inspections.schemas import Ids, Input, Text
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
