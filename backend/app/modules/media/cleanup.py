"""Очистка объектов по журналу с ограниченным захватом задач."""

import logging
import re
from collections.abc import Callable
from dataclasses import dataclass
from datetime import timedelta
from enum import Enum, auto
from hashlib import sha256
from uuid import UUID, uuid4

from sqlalchemy import and_, func, or_, select, update
from sqlalchemy.orm import Session

from app.integrations.storage.base import CHUNK_SIZE, StorageProvider
from app.integrations.storage.exceptions import StorageError, StorageObjectNotFoundError
from app.modules.checkout.models import CheckoutPhoto
from app.modules.inspections.models import InspectionPhoto
from app.modules.maintenance.models import MaintenancePhoto
from app.modules.media.config import KEY_PREFIX, MediaSettings
from app.modules.media.enums import UploadState, WriteOutcome
from app.modules.media.models import MediaFile, MediaUpload
from app.modules.reviews.models import ReviewEvidence

logger = logging.getLogger(__name__)
_KEY = re.compile(re.escape(KEY_PREFIX) + r"[0-9a-f]{32}\.(?:jpg|png|webp)")
_MAX_ATTEMPTS = 2_147_483_647
_UNCERTAIN = {WriteOutcome.UNKNOWN, WriteOutcome.UNCONFIRMED}


class Result(Enum):
    DELETED = auto()
    RECHECK = auto()
    RETRY = auto()
    BLOCKED = auto()
    STALE = auto()


@dataclass(frozen=True, slots=True)
class Claim:
    id: UUID
    token: UUID
    storage_key: str
    size: int
    digest: str
    outcome: WriteOutcome
    attempts: int


def _eligible():
    now = func.clock_timestamp()
    return or_(
        and_(MediaUpload.state == UploadState.PENDING, MediaUpload.lease_until <= now),
        and_(
            MediaUpload.state == UploadState.CLEANUP_PENDING,
            MediaUpload.next_cleanup_at <= now,
            or_(MediaUpload.lease_until.is_(None), MediaUpload.lease_until <= now),
        ),
    )


def candidates(factory: Callable[[], Session], limit: int) -> list[UUID]:
    with factory() as db:
        return list(db.scalars(
            select(MediaUpload.id).where(_eligible(), ~MediaUpload.cleanup_blocked)
            .order_by(func.coalesce(MediaUpload.next_cleanup_at, MediaUpload.lease_until),
                      MediaUpload.id)
            .limit(limit),
        ))


def _claim(factory: Callable[[], Session], settings: MediaSettings) -> Claim | None:
    with factory() as db, db.begin():
        entry = db.scalar(
            select(MediaUpload).where(_eligible(), ~MediaUpload.cleanup_blocked)
            .order_by(func.coalesce(MediaUpload.next_cleanup_at, MediaUpload.lease_until),
                      MediaUpload.id)
            .limit(1).with_for_update(skip_locked=True, of=MediaUpload),
        )
        if entry is None:
            return None
        now = db.scalar(select(func.clock_timestamp()))
        entry.state = UploadState.CLEANUP_PENDING
        entry.next_cleanup_at = now
        entry.cleanup_claim_id = uuid4()
        entry.lease_until = now + timedelta(seconds=settings.cleanup_lease_seconds)
        entry.cleanup_attempts = min(entry.cleanup_attempts + 1, _MAX_ATTEMPTS)
        return Claim(
            entry.id, entry.cleanup_claim_id, entry.storage_key, entry.reserved_size_bytes,
            entry.expected_sha256, entry.write_outcome, entry.cleanup_attempts,
        )


def _claim_filter(claim: Claim):
    return (
        MediaUpload.id == claim.id, MediaUpload.cleanup_claim_id == claim.token,
        MediaUpload.state == UploadState.CLEANUP_PENDING,
        MediaUpload.lease_until > func.clock_timestamp(), ~MediaUpload.cleanup_blocked,
    )


def _verify_claim(factory: Callable[[], Session], claim: Claim) -> Result | None:
    with factory() as db:
        active = db.scalar(
            select(
                select(MediaFile.id).where(MediaFile.storage_key == claim.storage_key).exists()
                | select(CheckoutPhoto.id).where(
                    CheckoutPhoto.storage_key == claim.storage_key,
                ).exists()
                | select(InspectionPhoto.id).where(
                    InspectionPhoto.storage_key == claim.storage_key,
                ).exists()
                | select(MaintenancePhoto.id).where(
                    MaintenancePhoto.storage_key == claim.storage_key,
                ).exists()
                | select(ReviewEvidence.id).where(
                    ReviewEvidence.storage_key == claim.storage_key,
                ).exists(),
            )
            .select_from(MediaUpload).where(*_claim_filter(claim)),
        )
    if active is None:
        return Result.STALE
    if active:
        return Result.BLOCKED
    return None


def _matches_object(storage: StorageProvider, claim: Claim) -> bool:
    digest = sha256()
    remaining = claim.size
    with storage.open(claim.storage_key) as stream:
        while chunk := stream.read(min(CHUNK_SIZE, remaining + 1)):
            remaining -= len(chunk)
            if remaining < 0:
                return False
            digest.update(chunk)
    return remaining == 0 and digest.hexdigest() == claim.digest


def _clean(factory: Callable[[], Session], storage: StorageProvider, claim: Claim) -> Result:
    unsafe = _verify_claim(factory, claim)
    if unsafe is not None:
        return unsafe
    if not _KEY.fullmatch(claim.storage_key) or claim.outcome == WriteOutcome.KEY_CONFLICT:
        return Result.BLOCKED
    if claim.outcome == WriteOutcome.REJECTED:
        return Result.DELETED
    try:
        if claim.outcome in _UNCERTAIN:
            try:
                if not _matches_object(storage, claim):
                    return Result.BLOCKED
            except StorageObjectNotFoundError:
                return Result.RECHECK
            if claim.outcome == WriteOutcome.UNCONFIRMED:
                # При остановке до записи исхода мог потеряться и отказ с занятым ключом.
                return Result.BLOCKED
            unsafe = _verify_claim(factory, claim)
            if unsafe is not None:
                return unsafe
        storage.delete(claim.storage_key)
    except (StorageError, OSError):
        return Result.RETRY
    # Даже после DELETE неопределённый PUT может позже опубликовать файл.
    return Result.RECHECK if claim.outcome in _UNCERTAIN else Result.DELETED


def _finish(factory: Callable[[], Session], claim: Claim, result: Result) -> bool:
    with factory() as db, db.begin():
        retry = result in {Result.RECHECK, Result.RETRY}
        delay = timedelta(seconds=min(86_400, 60 * 2 ** min(claim.attempts - 1, 11)))
        update_result = db.execute(update(MediaUpload).where(*_claim_filter(claim)).values(
            state=UploadState.DELETED if result == Result.DELETED else UploadState.CLEANUP_PENDING,
            lease_until=None,
            cleanup_claim_id=None,
            cleanup_blocked=result == Result.BLOCKED,
            next_cleanup_at=func.clock_timestamp() + delay if retry else None,
        ))
        return update_result.rowcount == 1


def run_batch(
    factory: Callable[[], Session], storage: StorageProvider, settings: MediaSettings, limit: int,
) -> dict[Result, int]:
    if limit < 1:
        raise ValueError("Размер пачки должен быть положительным")
    results = dict.fromkeys(Result, 0)
    for _ in range(limit):
        claim = _claim(factory, settings)
        if claim is None:
            break
        result = _clean(factory, storage, claim)
        if result != Result.STALE and not _finish(factory, claim, result):
            result = Result.STALE
        if result in {Result.BLOCKED, Result.RETRY}:
            logger.warning("Результат очистки попытки %s: %s", claim.id, result.name)
        results[result] += 1
    return results
