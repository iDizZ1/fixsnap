"""Хеш снимка и отдельный домен HMAC для кодов подписи."""

import hashlib
import hmac
import json
from datetime import UTC, date, datetime
from decimal import Decimal
from enum import Enum
from uuid import UUID


def _json_default(value: object) -> str:
    if isinstance(value, datetime):
        if value.utcoffset() is None:
            raise ValueError("В снимке требуется дата с часовым поясом")
        return value.astimezone(UTC).isoformat(timespec="microseconds")
    if isinstance(value, Enum):
        return str(value.value)
    if isinstance(value, (date, Decimal, UUID)):
        return str(value)
    raise TypeError("Неподдерживаемый тип данных снимка")


def canonical_bytes(snapshot: dict) -> bytes:
    return json.dumps(
        snapshot, sort_keys=True, separators=(",", ":"), ensure_ascii=False,
        allow_nan=False, default=_json_default,
    ).encode("utf-8")


def snapshot_digest(snapshot: dict) -> str:
    return hashlib.sha256(canonical_bytes(snapshot)).hexdigest()


def signature_code_hmac(
    secret: bytes, challenge_id: UUID, revision_id: UUID, digest: str,
    actor_id: UUID, phone: str, code: str,
) -> bytes:
    payload = f"act-signature:v1:{challenge_id}:{revision_id}:{digest}:{actor_id}:{phone}:{code}"
    return hmac.digest(secret, payload.encode("ascii"), "sha256")
