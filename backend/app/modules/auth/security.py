import hashlib
import hmac
import re
import secrets
from dataclasses import dataclass
from datetime import datetime, timedelta
from uuid import UUID

import jwt
import phonenumbers

from app.modules.auth.config import AuthSettings
from app.modules.auth.enums import ChallengePurpose, DeliveryChannel

OTP_LENGTH = 6
PHONE_INPUT_MAX_LENGTH = 64
REFRESH_TOKEN_LENGTH = 80
_REFRESH_PATTERN = re.compile(r"([0-9a-f-]{36})\.([A-Za-z0-9_-]{43})")
_ACCESS_CLAIMS = ("sub", "sid", "iss", "aud", "iat", "exp", "jti", "token_type")


@dataclass(frozen=True)
class AccessClaims:
    user_id: UUID
    session_id: UUID


def normalize_phone(phone: str) -> str:
    if len(phone) > PHONE_INPUT_MAX_LENGTH or not phone.strip().startswith("+"):
        raise ValueError("Укажите телефон в международном формате")
    try:
        parsed = phonenumbers.parse(phone.strip(), None)
    except phonenumbers.NumberParseException:
        raise ValueError("Некорректный номер телефона") from None
    if parsed.extension or not phonenumbers.is_valid_number(parsed):
        raise ValueError("Некорректный номер телефона")
    return phonenumbers.format_number(parsed, phonenumbers.PhoneNumberFormat.E164)


def generate_otp() -> str:
    return f"{secrets.randbelow(10 ** OTP_LENGTH):0{OTP_LENGTH}d}"


def make_code_hmac(
    key: bytes,
    challenge_id: UUID,
    phone: str,
    purpose: ChallengePurpose,
    channel: DeliveryChannel,
    code: str,
) -> bytes:
    message = f"{challenge_id}:{phone}:{purpose}:{channel}:{code}".encode("ascii")
    return hmac.digest(key, message, "sha256")


def generate_refresh_token(session_id: UUID) -> str:
    return f"{session_id}.{secrets.token_urlsafe(32)}"


def refresh_session_id(token: str) -> UUID:
    match = _REFRESH_PATTERN.fullmatch(token)
    if match is None:
        raise ValueError("Некорректный токен обновления")
    return UUID(match[1])


def hash_refresh_token(token: str) -> bytes:
    return hashlib.sha256(token.encode("ascii")).digest()


def create_access_token(
    settings: AuthSettings,
    user_id: UUID,
    session_id: UUID,
    session_expires_at: datetime,
    now: datetime,
) -> tuple[str, int]:
    issued_at = int(now.timestamp())
    expires_at = int(
        min(session_expires_at, now + timedelta(seconds=settings.access_ttl_seconds)).timestamp(),
    )
    claims = {
        "sub": str(user_id),
        "sid": str(session_id),
        "iss": settings.jwt_issuer,
        "aud": settings.jwt_audience,
        "iat": issued_at,
        "exp": expires_at,
        "jti": secrets.token_urlsafe(16),
        "token_type": "access",
    }
    token = jwt.encode(
        claims, settings.jwt_secret.get_secret_value(), algorithm=settings.jwt_algorithm,
    )
    return token, max(0, expires_at - issued_at)


def decode_access_token(settings: AuthSettings, token: str) -> AccessClaims:
    claims = jwt.decode(
        token,
        settings.jwt_secret.get_secret_value(),
        algorithms=[settings.jwt_algorithm],
        audience=settings.jwt_audience,
        issuer=settings.jwt_issuer,
        options={"require": _ACCESS_CLAIMS, "strict_aud": True},
    )
    if (
        claims["token_type"] != "access"
        or not isinstance(claims["sid"], str)
        or type(claims["iat"]) is not int
        or type(claims["exp"]) is not int
        or claims["exp"] <= claims["iat"]
    ):
        raise jwt.InvalidTokenError("Некорректные поля токена доступа")
    try:
        return AccessClaims(user_id=UUID(claims["sub"]), session_id=UUID(claims["sid"]))
    except ValueError:
        raise jwt.InvalidTokenError("Некорректный идентификатор в токене доступа") from None
