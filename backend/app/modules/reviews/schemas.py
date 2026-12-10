from datetime import datetime
from typing import Annotated
from uuid import UUID

from pydantic import (
    AfterValidator,
    BaseModel,
    ConfigDict,
    Field,
    Json,
    StringConstraints,
    field_validator,
    model_validator,
)

from app.modules.contracts.permissions import ContractPermission
from app.modules.inventory.enums import InventoryStatus, ItemCondition
from app.modules.inventory.schemas import (
    Description,
    InventoryCommand,
    Label,
    Name,
    RevisionResult,
    _description,
)
from app.modules.media.schemas import PhotoMetadata, UploadFields
from app.modules.reviews.enums import Resolution, ReviewOrigin, ReviewStatus, RoundState

Comment = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000),
    AfterValidator(_description),
]
Reason = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500),
    AfterValidator(_description),
]


class RoundCommand(InventoryCommand):
    review_id: UUID


class ReturnCommand(RoundCommand):
    reason: Reason


class ResolveCommand(RoundCommand):
    decision: Resolution
    comment: Comment | None = None

    @model_validator(mode="after")
    def require_position(self) -> "ResolveCommand":
        if self.decision == Resolution.KEEP_AS_IS and self.comment is None:
            raise ValueError("Укажите позицию владельца")
        return self


class ProposedChanges(BaseModel):
    model_config = ConfigDict(extra="forbid")

    condition: ItemCondition | None = None
    description: Description | None = None

    @field_validator("condition")
    @classmethod
    def require_condition(cls, value: ItemCondition | None) -> ItemCondition:
        if value is None:
            raise ValueError("Состояние нельзя очистить")
        return value


class ReviewUploadFields(UploadFields):
    review_id: UUID


class DisputeFields(ReviewUploadFields):
    comment: Comment
    proposed_changes: Json[ProposedChanges] | None = None

    def changes(self) -> dict | None:
        if self.proposed_changes is None:
            return None
        return self.proposed_changes.model_dump(mode="json", exclude_unset=True) or None


class AdditionFields(ReviewUploadFields):
    name: Name
    condition: ItemCondition
    category: Label | None = None
    description: Description | None = None
    comment: Comment | None = None

    def changes(self) -> dict:
        return self.model_dump(
            mode="json", include={"name", "condition", "category", "description"},
        )


class EvidenceDetails(PhotoMetadata):
    item_review_id: UUID


class Blocker(BaseModel):
    code: str
    room_id: UUID | None = None
    item_id: UUID | None = None


class Counts(BaseModel):
    total: int = 0
    pending: int = 0
    confirmed: int = 0
    disputed: int = 0
    disagreement: int = 0
    resolved: int = 0


class RoomProgress(Counts):
    room_id: UUID
    allowed_actions: list[ContractPermission]


class Position(BaseModel):
    user_id: UUID
    decided_at: datetime
    comment: str | None


class TenantPosition(Position):
    proposed_changes: dict | None
    evidence: EvidenceDetails | None


class OwnerPosition(Position):
    decision: Resolution


class ItemDetails(BaseModel):
    item_review_id: UUID
    item_id: UUID
    room_id: UUID
    review_status: ReviewStatus
    origin: ReviewOrigin
    baseline: dict | None
    room_snapshot: dict
    tenant: TenantPosition | None
    owner: OwnerPosition | None
    result: dict | None
    agreed_comment: str | None
    allowed_actions: list[ContractPermission]


class RoundSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True, populate_by_name=True)

    review_id: UUID = Field(validation_alias="id")
    round_number: int
    state: RoundState
    submitted_by_user_id: UUID
    submitted_revision: int
    submitted_at: datetime
    returned_by_user_id: UUID | None
    returned_at: datetime | None
    return_reason: str | None


class RoundDetails(RoundSummary):
    rooms_snapshot: list[dict]
    items: list[ItemDetails]


class RoundList(BaseModel):
    items: list[RoundSummary]
    total: int
    limit: int
    offset: int


class ReviewDetails(RevisionResult):
    inventory_id: UUID
    inventory_status: InventoryStatus
    review_id: UUID | None
    round_number: int | None
    submitted_revision: int | None
    review_ready: bool
    can_submit: bool
    submission_blockers: list[Blocker]
    diagnostics: list[str]
    progress: Counts | None
    rooms: list[RoomProgress]
    items: list[ItemDetails]
    allowed_actions: list[ContractPermission]


class MutationResult(RevisionResult):
    review_id: UUID


class RoundResult(MutationResult):
    round: RoundSummary


class ItemResult(MutationResult):
    item: ItemDetails


class RoomResult(MutationResult):
    room_id: UUID
    confirmed: int


class EvidenceResult(MutationResult):
    item_id: UUID
    item_review_id: UUID
    evidence: EvidenceDetails
