from datetime import datetime
from uuid import UUID

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    LargeBinary,
    String,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.db.mixins import UUIDMixin
from app.db.types import enum_type
from app.modules.auth.enums import ChallengePurpose, DeliveryChannel, DeliveryStatus
from app.modules.users.models import User


class AuthChallenge(UUIDMixin, Base):
    __tablename__ = "auth_challenges"
    __table_args__ = (
        CheckConstraint("phone_e164 ~ '^[+][1-9][0-9]{1,14}$'", name="phone_format"),
        CheckConstraint("octet_length(code_hmac) = 32", name="code_hmac_length"),
        CheckConstraint("expires_at > created_at", name="valid_expiry"),
        CheckConstraint("max_attempts > 0", name="positive_max_attempts"),
        CheckConstraint("attempts_used BETWEEN 0 AND max_attempts", name="valid_attempts"),
        CheckConstraint("consumed_at IS NULL OR invalidated_at IS NULL", name="single_close"),
        Index("ix_auth_challenges_phone_purpose_created", "phone_e164", "purpose", "created_at"),
        Index(
            "uq_auth_challenges_open_phone_purpose",
            "phone_e164",
            "purpose",
            unique=True,
            postgresql_where=text("consumed_at IS NULL AND invalidated_at IS NULL"),
        ),
    )

    phone_e164: Mapped[str] = mapped_column(String(16))
    purpose: Mapped[ChallengePurpose] = mapped_column(
        enum_type(ChallengePurpose, name="purpose", length=32), server_default="LOGIN",
    )
    channel: Mapped[DeliveryChannel] = mapped_column(
        enum_type(DeliveryChannel, name="channel", length=16), server_default="SMS",
    )
    provider: Mapped[str] = mapped_column(String(64))
    provider_request_id: Mapped[str | None] = mapped_column(String(128))
    code_hmac: Mapped[bytes] = mapped_column(LargeBinary)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    attempts_used: Mapped[int] = mapped_column(server_default=text("0"))
    max_attempts: Mapped[int]
    delivery_status: Mapped[DeliveryStatus] = mapped_column(
        enum_type(DeliveryStatus, name="delivery_status", length=16), server_default="PENDING",
    )
    last_sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    consumed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    invalidated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class AuthSession(UUIDMixin, Base):
    __tablename__ = "auth_sessions"
    __table_args__ = (
        UniqueConstraint("refresh_token_hash"),
        CheckConstraint("octet_length(refresh_token_hash) = 32", name="refresh_hash_length"),
        CheckConstraint("expires_at > created_at", name="valid_expiry"),
        CheckConstraint("last_used_at >= created_at", name="valid_last_use"),
    )

    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"), index=True)
    refresh_token_hash: Mapped[bytes] = mapped_column(LargeBinary)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    last_used_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    user: Mapped[User] = relationship()


class AuthRateLimit(UUIDMixin, Base):
    __tablename__ = "auth_rate_limits"
    __table_args__ = (
        UniqueConstraint("scope", "subject_hmac", "window_start"),
        CheckConstraint("octet_length(subject_hmac) = 32", name="subject_hmac_length"),
        CheckConstraint("window_end > window_start", name="valid_window"),
        CheckConstraint("requests_count >= 0", name="nonnegative_count"),
    )

    scope: Mapped[str] = mapped_column(String(32))
    subject_hmac: Mapped[bytes] = mapped_column(LargeBinary)
    window_start: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    window_end: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    requests_count: Mapped[int] = mapped_column(server_default=text("0"))
