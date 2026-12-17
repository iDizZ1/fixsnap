"""Контракт подготовки и подписания конкретной редакции акта."""

from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator

from app.modules.acts.enums import ActDisplayStatus, ActKind, ActRevisionState
from app.modules.contracts.enums import ContractRole, ContractStatus
from app.modules.inventory.enums import InventoryStatus

Revision = Annotated[int, Field(strict=True, ge=1, le=9_223_372_036_854_775_807)]
Digest = Annotated[str, StringConstraints(strict=True, pattern=r"^[0-9a-f]{64}$")]
Otp = Annotated[str, StringConstraints(strict=True, pattern=r"^[0-9]{6}$")]


class Command(BaseModel):
    model_config = ConfigDict(extra="forbid", hide_input_in_errors=True)


class PrepareCommand(Command):
    review_id: UUID
    expected_revision: Revision


class RevisionCommand(Command):
    expected_sha256: Digest


class SignCommand(RevisionCommand):
    challenge_id: UUID
    code: Otp = Field(repr=False)
    accepted: Literal[True]

    @field_validator("accepted", mode="before")
    @classmethod
    def require_consent(cls, value: object) -> object:
        if value is not True:
            raise ValueError("Необходимо явно подтвердить ознакомление с актом")
        return value


class SignatureDetails(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    user_id: UUID
    role: ContractRole
    signed_at: datetime
    revoked_at: datetime | None


class ActRevisionSummary(BaseModel):
    id: UUID
    act_id: UUID
    kind: ActKind
    revision_number: int
    review_id: UUID | None
    checkout_id: UUID | None
    checkout_version: int | None
    finalized_checkout_version: int | None
    inventory_revision: int
    sha256: Digest
    state: ActRevisionState
    display_status: ActDisplayStatus
    has_disagreements: bool
    created_at: datetime
    signed_at: datetime | None
    superseded_at: datetime | None
    finalized_inventory_revision: int | None
    signatures: list[SignatureDetails]


class ActRevisionDetails(ActRevisionSummary):
    snapshot: dict


class ActMutationResult(BaseModel):
    checkout_version: int | None = None
    checkout_status: str | None = None
    act: ActRevisionDetails
    inventory_revision: int
    inventory_status: InventoryStatus
    lifecycle_status: ContractStatus


class SignatureChallengeIssued(BaseModel):
    challenge_id: UUID
    revision_id: UUID
    sha256: Digest
    expires_in: int
    resend_after: int


class ActList(BaseModel):
    items: list[ActRevisionSummary]
    total: int
    limit: int
    offset: int


class ApiErrorBody(BaseModel):
    code: str
    message: str
    details: dict[str, object]


class ApiError(BaseModel):
    error: ApiErrorBody
