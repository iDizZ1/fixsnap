"""Короткие транзакции захвата и завершения фоновой доставки."""

import logging
from dataclasses import dataclass
from datetime import timedelta
from enum import StrEnum
from random import uniform
from uuid import UUID, uuid4

from sqlalchemy import func, select, update

from app.modules.acts.models import ActRevision, ActSignature
from app.modules.contracts.models import Contract
from app.modules.contracts.permissions import get_contract_participant
from app.modules.documents.models import ActDocument
from app.modules.inspections.models import Inspection
from app.modules.inventory.models import Inventory
from app.modules.notifications.events import EventType
from app.modules.notifications.models import NotificationDelivery as Delivery
from app.modules.notifications.models import NotificationEvent as Event
from app.modules.notifications.reminders import due_key
from app.modules.reviews.models import InventoryReview, ItemReview

ATTEMPT_LIMIT = 5
LEASE_SECONDS = 60
logger = logging.getLogger(__name__)


class Outcome(StrEnum):
    SIMULATED = "SIMULATED"
    TEMPORARY_FAILURE = "TEMPORARY_FAILURE"
    PERMANENT_FAILURE = "PERMANENT_FAILURE"


@dataclass(frozen=True)
class Claim:
    id: UUID
    token: UUID


def local_stub(_event_id: UUID) -> Outcome:
    return Outcome.SIMULATED


def clock(db):
    return db.scalar(select(func.clock_timestamp()))


def claim_next(factory):
    with factory.begin() as db:
        now = clock(db)
        task = db.scalar(select(Delivery).where(
            Delivery.channel == "STUB",
            (Delivery.next_attempt_at <= now) | (Delivery.lease_until <= now),
        ).order_by(func.coalesce(Delivery.next_attempt_at, Delivery.lease_until), Delivery.id)
            .limit(1).with_for_update(skip_locked=True))
        if task is None:
            return None
        if task.attempt_count >= ATTEMPT_LIMIT:
            release(task, "FAILED", "LEASE_EXPIRED")
            logger.warning("Исчерпаны попытки доставки %s: LEASE_EXPIRED", task.id)
            return "FAILED"
        task.status, task.claim_token, task.next_attempt_at = "PROCESSING", uuid4(), None
        task.lease_until = clock(db) + timedelta(seconds=LEASE_SECONDS)
        task.attempt_count += 1
        return Claim(task.id, task.claim_token)


def release(task, status, error=None, next_attempt_at=None):
    task.status = status
    task.last_error_code = error
    task.next_attempt_at = next_attempt_at
    task.claim_token = task.lease_until = None


def admissible(db, event, now):
    if get_contract_participant(db, event.contract_id, event.recipient_user_id) is None:
        return False
    lifecycle = db.scalar(select(Contract.lifecycle_status).where(
        Contract.id == event.contract_id,
    ))
    if lifecycle == "CANCELLED":
        return False
    match event.event_type:
        case EventType.INVENTORY_SUBMITTED | EventType.REVIEW_RESPONSE_REQUIRED:
            review = db.get(InventoryReview, event.aggregate_id)
            if review is None or review.state != "OPEN":
                return False
            if event.event_type == EventType.REVIEW_RESPONSE_REQUIRED:
                position = db.get(ItemReview, UUID(event.idempotency_key))
                return position is not None and position.status == "DISPUTED"
        case EventType.ACT_READY_FOR_SIGNATURE:
            revision = db.get(ActRevision, event.aggregate_id)
            inventory_version = db.scalar(select(Inventory.revision).where(
                Inventory.contract_id == event.contract_id,
            ))
            if (revision is None or revision.state != "PREPARED"
                    or revision.inventory_revision != inventory_version):
                return False
            signature = db.scalar(select(ActSignature.id).where(
                ActSignature.revision_id == revision.id,
                ActSignature.user_id == event.recipient_user_id,
                ActSignature.revoked_at.is_(None),
            ))
            return signature is None
        case EventType.INSPECTION_REQUESTED:
            inspection = db.get(Inspection, event.aggregate_id)
            return inspection is not None and inspection.status == "REQUESTED"
        case EventType.CHECKOUT_REMINDER:
            return due_key(db, event.contract_id, now) == event.idempotency_key
        case EventType.PDF_READY:
            document = db.get(ActDocument, event.aggregate_id)
            return document is not None and document.state == "READY"
    return True


def live_task(db, claim):
    task = db.get(Delivery, claim.id, with_for_update=True)
    if (task is not None and task.status == "PROCESSING" and task.claim_token == claim.token
            and task.lease_until > clock(db)):
        return task
    return None


def finish(factory, claim, outcome):
    with factory.begin() as db:
        task = live_task(db, claim)
        if task is None:
            return "LOST_CLAIM"
        if outcome == Outcome.SIMULATED:
            release(task, "SIMULATED")
        elif outcome == Outcome.PERMANENT_FAILURE or task.attempt_count >= ATTEMPT_LIMIT:
            release(task, "FAILED", outcome.value)
            logger.warning("Ошибка доставки %s: %s", task.id, outcome.value)
        else:
            seconds = min(900, 30 * 2 ** (task.attempt_count - 1) * uniform(1, 1.25))
            release(task, "RETRY_WAIT", outcome.value, clock(db) + timedelta(seconds=seconds))
        return task.status


def run_one(factory, adapter=local_stub):
    claim = claim_next(factory)
    if not isinstance(claim, Claim):
        return claim
    with factory.begin() as db:
        task = live_task(db, claim)
        if task is None:
            return "LOST_CLAIM"
        event_id = task.event_id
        if not admissible(db, db.get(Event, event_id), clock(db)):
            release(task, "CANCELLED", "EVENT_NO_LONGER_APPLICABLE")
            return "CANCELLED"
    try:
        outcome = Outcome(adapter(event_id))
    except Exception:
        outcome = Outcome.TEMPORARY_FAILURE
    return finish(factory, claim, outcome)


def retry_failed(factory, delivery_id):
    with factory.begin() as db:
        retried = db.scalar(update(Delivery).where(
            Delivery.id == delivery_id, Delivery.status == "FAILED", Delivery.channel == "STUB",
        ).values(
            status="PENDING", attempt_count=0, next_attempt_at=func.clock_timestamp(),
            last_error_code=None, provider_message_id=None,
        ).returning(Delivery.id))
        return retried is not None
