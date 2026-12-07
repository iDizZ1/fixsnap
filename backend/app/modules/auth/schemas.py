from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.modules.auth.security import OTP_LENGTH, PHONE_INPUT_MAX_LENGTH, REFRESH_TOKEN_LENGTH
from app.modules.users.schemas import Profile


class AuthRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ChallengeRequest(AuthRequest):
    phone: Annotated[str, Field(max_length=PHONE_INPUT_MAX_LENGTH)]


class VerifyRequest(AuthRequest):
    challenge_id: UUID
    code: Annotated[
        str, Field(min_length=OTP_LENGTH, max_length=OTP_LENGTH, pattern=r"^[0-9]+$"),
    ]


class RefreshRequest(AuthRequest):
    refresh_token: Annotated[str, Field(min_length=1, max_length=REFRESH_TOKEN_LENGTH)]


class ChallengeResponse(BaseModel):
    challenge_id: UUID
    expires_in: int
    resend_after: int


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: Literal["bearer"] = "bearer"
    expires_in: int


class VerifyResponse(TokenResponse):
    user: Profile
    is_new_user: bool
