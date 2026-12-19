"""Запись уведомлений в транзакции вызывающей команды."""

from enum import StrEnum
from uuid import UUID, uuid4

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.modules.contracts.enums import ContractRole
from app.modules.contracts.models import ContractParticipant
from app.modules.notifications.config import stub_enabled
from app.modules.notifications.models import (
    NotificationDelivery,
    NotificationEvent,
    UserNotification,
)
from app.modules.users.models import User


class EventType(StrEnum):
    INVITATION_ACCEPTED = "INVITATION_ACCEPTED"
    INVENTORY_SUBMITTED = "INVENTORY_SUBMITTED"
    REVIEW_RESPONSE_REQUIRED = "REVIEW_RESPONSE_REQUIRED"
    ACT_READY_FOR_SIGNATURE = "ACT_READY_FOR_SIGNATURE"
    ACT_SIGNED = "ACT_SIGNED"
    MAINTENANCE_PUBLISHED = "MAINTENANCE_PUBLISHED"
    MAINTENANCE_ANSWERED = "MAINTENANCE_ANSWERED"
    INSPECTION_REQUESTED = "INSPECTION_REQUESTED"
    CHECKOUT_REMINDER = "CHECKOUT_REMINDER"
    PDF_READY = "PDF_READY"


AGGREGATES = {
    EventType.INVITATION_ACCEPTED: "INVITATION",
    EventType.INVENTORY_SUBMITTED: "REVIEW",
    EventType.REVIEW_RESPONSE_REQUIRED: "REVIEW",
    EventType.ACT_READY_FOR_SIGNATURE: "ACT_REVISION",
    EventType.ACT_SIGNED: "ACT_REVISION",
    EventType.MAINTENANCE_PUBLISHED: "MAINTENANCE_REQUEST",
    EventType.MAINTENANCE_ANSWERED: "MAINTENANCE_REQUEST",
    EventType.INSPECTION_REQUESTED: "INSPECTION",
    EventType.CHECKOUT_REMINDER: "CONTRACT",
    EventType.PDF_READY: "DOCUMENT",
}


def publish(
    db: Session, event_type: EventType, contract_id: UUID, aggregate_id: UUID, *,
    role: ContractRole | None = None, actor_id: UUID | None = None, key: str | None = None,
) -> int:
    recipients = select(ContractParticipant.user_id).join(User).where(
        ContractParticipant.contract_id == contract_id, User.deactivated_at.is_(None),
    ).order_by(ContractParticipant.user_id)
    if role is not None:
        recipients = recipients.where(ContractParticipant.role == role)
    if actor_id is not None:
        recipients = recipients.where(ContractParticipant.user_id != actor_id)

    created = 0
    for recipient in db.scalars(recipients):
        event_id = db.scalar(insert(NotificationEvent).values(
            id=uuid4(), event_type=event_type, aggregate_type=AGGREGATES[event_type],
            contract_id=contract_id, aggregate_id=aggregate_id, recipient_user_id=recipient,
            idempotency_key=key or str(aggregate_id), template_version=1,
            created_at=func.clock_timestamp(),
        ).on_conflict_do_nothing(
            index_elements=["event_type", "idempotency_key", "recipient_user_id"],
        ).returning(NotificationEvent.id))
        if event_id is None:
            continue
        db.add(UserNotification(id=event_id))
        if stub_enabled():
            db.add(NotificationDelivery(
                event_id=event_id, channel="STUB", status="PENDING", attempt_count=0,
                next_attempt_at=func.clock_timestamp(),
            ))
        created += 1
    return created
