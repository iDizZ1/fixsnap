from datetime import datetime
from uuid import UUID

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, String, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.db.mixins import UUIDMixin


class NotificationEvent(UUIDMixin, Base):
    __tablename__ = "notification_events"
    __table_args__ = (
        UniqueConstraint("event_type", "idempotency_key", "recipient_user_id"),
    )

    event_type: Mapped[str] = mapped_column(String(40))
    aggregate_type: Mapped[str] = mapped_column(String(24))
    aggregate_id: Mapped[UUID]
    contract_id: Mapped[UUID] = mapped_column(ForeignKey("contracts.id", ondelete="RESTRICT"))
    recipient_user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    idempotency_key: Mapped[str] = mapped_column(String(80))
    template_version: Mapped[int]
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class UserNotification(Base):
    __tablename__ = "user_notifications"

    id: Mapped[UUID] = mapped_column(
        ForeignKey("notification_events.id", ondelete="RESTRICT"), primary_key=True,
    )
    read_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class NotificationDelivery(UUIDMixin, Base):
    __tablename__ = "notification_deliveries"
    __table_args__ = (
        UniqueConstraint("event_id", "channel"),
        CheckConstraint("channel = 'STUB'", name="channel"),
        CheckConstraint("attempt_count >= 0", name="attempt_count"),
        CheckConstraint(
            "status IN ('PENDING', 'PROCESSING', 'RETRY_WAIT', 'FAILED', 'CANCELLED', 'SIMULATED')",
            name="status",
        ),
        CheckConstraint(
            "(status = 'PROCESSING') = (claim_token IS NOT NULL) AND "
            "(status = 'PROCESSING') = (lease_until IS NOT NULL) AND "
            "(status IN ('PENDING', 'RETRY_WAIT')) = (next_attempt_at IS NOT NULL)",
            name="claim_state",
        ),
        Index("ix_notification_deliveries_due", "next_attempt_at"),
        Index("ix_notification_deliveries_lease", "lease_until"),
    )

    event_id: Mapped[UUID] = mapped_column(
        ForeignKey("notification_events.id", ondelete="RESTRICT"),
    )
    channel: Mapped[str] = mapped_column(String(16))
    status: Mapped[str] = mapped_column(String(16))
    attempt_count: Mapped[int]
    next_attempt_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    lease_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    claim_token: Mapped[UUID | None]
    last_error_code: Mapped[str | None] = mapped_column(String(40))
    provider_message_id: Mapped[str | None] = mapped_column(String(128))


Index(
    "ix_notification_events_recipient_order", NotificationEvent.recipient_user_id,
    NotificationEvent.created_at.desc(), NotificationEvent.id.desc(),
)
