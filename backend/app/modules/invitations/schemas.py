from datetime import datetime
from typing import Annotated, Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, StringConstraints, model_validator

from app.modules.invitations.enums import InvitationStatus

Token = Annotated[str, StringConstraints(strict=True, pattern=r"^[A-Za-z0-9_-]{43}$")]
Code = Annotated[str, StringConstraints(strict=True, pattern=r"^[0-9]{6}$")]


class InvitationCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    recipient_phone: Annotated[str, StringConstraints(strict=True, min_length=1, max_length=64)]


class InvitationCredentials(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        json_schema_extra={
            "oneOf": [
                {"required": ["token"], "not": {"required": ["code"]}},
                {"required": ["code"], "not": {"required": ["token"]}},
            ],
        },
    )
    token: Token | None = None
    code: Code | None = None

    @model_validator(mode="before")
    @classmethod
    def validate_credential_choice(cls, data: Any) -> Any:
        if isinstance(data, dict):
            fields = data.keys() & {"token", "code"}
            if len(fields) != 1 or data[next(iter(fields))] is None:
                raise ValueError("Передайте один секрет приглашения")
        return data


class InvitationSummary(BaseModel):
    id: UUID
    contract_id: UUID
    status: InvitationStatus
    recipient_phone_e164: str
    created_at: datetime
    expires_at: datetime


class InvitationIssued(InvitationSummary):
    token: str
    code: str
    invite_url: str | None


class InvitationDetails(InvitationSummary):
    accepted_by_user_id: UUID | None
    accepted_at: datetime | None
    revoked_at: datetime | None


class InvitationList(BaseModel):
    items: list[InvitationDetails]
    limit: int
    offset: int
    total: int


class InvitationPreview(BaseModel):
    invitation_id: UUID
    city: str
    expires_at: datetime


class InvitationAccepted(BaseModel):
    invitation_id: UUID
    contract_id: UUID
    property_id: UUID
    role: Literal["TENANT"] = "TENANT"


class ErrorDetail(BaseModel):
    code: str
    message: str
    details: dict[str, object]


class InvitationApiError(BaseModel):
    error: ErrorDetail
