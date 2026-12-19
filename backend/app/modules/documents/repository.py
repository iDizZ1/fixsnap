"""Короткие транзакции очереди. Сначала документ, затем попытка."""

from dataclasses import dataclass
from datetime import timedelta
from uuid import UUID, uuid4

from sqlalchemy import func, select

from app.modules.acts.models import Act, ActRevision
from app.modules.documents.models import ActDocument as Document
from app.modules.documents.models import DocumentStorageAttempt as Attempt
from app.modules.notifications import events as notifications


class LostClaim(Exception):
    """Захват уже принадлежит другому процессу или истёк."""


@dataclass(frozen=True)
class Claim:
    id: UUID
    token: UUID
    candidate: UUID | None


def clock(db):
    return db.scalar(select(func.clock_timestamp()))


def candidate(db, uid):
    return db.scalar(select(Attempt).where(
        Attempt.document_id == uid, Attempt.state == "CANDIDATE",
    ).with_for_update())


def locked(db, claim):
    doc = db.get(Document, claim.id, with_for_update=True)
    if (doc.state != "PROCESSING" or doc.claim_token != claim.token
            or doc.lease_until <= clock(db)):
        raise LostClaim()
    return doc


def release(doc):
    doc.lease_until = doc.claim_token = doc.available_at = None


def fail(db, doc, config, code, *, reconcile=False, permanent=False):
    now = clock(db)
    release(doc)
    doc.last_error_code = code
    count = doc.reconcile_cycle_attempts if reconcile else doc.generation_cycle_attempts
    limit = config.max_reconcile_attempts if reconcile else config.max_generation_attempts
    if permanent or count >= limit:
        doc.state, doc.failed_at = "FAILED", now
    else:
        doc.state = "RETRY_WAIT"
        delay = config.retry_base_seconds * 2 ** min(24, max(0, count - 1))
        doc.available_at = now + timedelta(seconds=min(delay, config.retry_max_seconds))
    return doc.state


def claim_next(factory, config):
    with factory.begin() as db:
        now = clock(db)
        doc = db.scalar(select(Document).where(
            (Document.available_at <= now) | (Document.lease_until <= now)
        ).order_by(func.coalesce(Document.available_at, Document.lease_until), Document.id)
            .limit(1).with_for_update(skip_locked=True))
        if doc is None:
            return None
        attempt = candidate(db, doc.id)
        if attempt:
            if doc.reconcile_cycle_attempts >= config.max_reconcile_attempts:
                return fail(db, doc, config, "WRITE_UNCONFIRMED", reconcile=True)
            doc.reconcile_attempts += 1
            doc.reconcile_cycle_attempts += 1
        else:
            if doc.generation_cycle_attempts >= config.max_generation_attempts:
                return fail(db, doc, config, "GENERATION_LIMIT")
            doc.generation_attempts += 1
            doc.generation_cycle_attempts += 1
        doc.state, doc.claim_token, doc.available_at = "PROCESSING", uuid4(), None
        doc.lease_until = now + timedelta(seconds=config.lease_seconds)
        return Claim(doc.id, doc.claim_token, attempt.id if attempt else None)


def renew(factory, claim, config):
    with factory.begin() as db:
        doc = locked(db, claim)
        doc.lease_until = clock(db) + timedelta(seconds=config.lease_seconds)


def publish(factory, claim, aid):
    with factory.begin() as db:
        doc = locked(db, claim)
        attempt = candidate(db, doc.id)
        if not attempt or attempt.id != aid:
            raise LostClaim()
        release(doc)
        doc.state, doc.final_attempt_id, doc.last_error_code = "READY", aid, None
        doc.ready_at = attempt.confirmed_at = clock(db)
        attempt.state, attempt.write_outcome = "REFERENCED", "CONFIRMED"
        contract_id = db.execute(
            select(Act.contract_id).join(ActRevision, ActRevision.act_id == Act.id)
            .where(ActRevision.id == doc.act_revision_id),
        ).scalar_one()
        notifications.publish(db, notifications.EventType.PDF_READY, contract_id, doc.id)
    return "READY"
