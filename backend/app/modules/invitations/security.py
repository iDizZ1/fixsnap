import hashlib
import hmac
import secrets

from app.modules.invitations.config import InvitationSettings
from app.modules.invitations.enums import InvitationRateScope


def generate_token() -> str:
    return secrets.token_urlsafe(32)


def generate_code() -> str:
    return f"{secrets.randbelow(1_000_000):06d}"


def hash_token(token: str) -> bytes:
    return hashlib.sha256(token.encode("ascii")).digest()


def make_code_hmac(settings: InvitationSettings, phone: str, code: str) -> bytes:
    message = f"fixsnap:invitation:code:v1:{phone}:{code}".encode("ascii")
    return hmac.digest(settings.code_hmac_secret.get_secret_value().encode(), message, "sha256")


def hash_subject(settings: InvitationSettings, scope: InvitationRateScope, subject: str) -> bytes:
    message = f"fixsnap:invitation:limit:v1:{scope}:{subject}".encode()
    return hmac.digest(settings.rate_limit_secret.get_secret_value().encode(), message, "sha256")


def build_invite_url(settings: InvitationSettings, token: str) -> str | None:
    if settings.link_base_url is None:
        return None
    return f"{settings.link_base_url}#token={token}"
