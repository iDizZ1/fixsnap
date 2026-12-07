from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING
from uuid import UUID

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    LargeBinary,
    String,
    UniqueConstraint,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.db.mixins import TimestampMixin, UUIDMixin
from app.db.types import enum_type
from app.modules.invitations.enums import InvitationRateScope, InvitationStatus

if TYPE_CHECKING:
    from app.modules.contracts.models import Contract
    from app.modules.users.models import User


class ContractInvitation(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "contract_invitations"
    __table_args__ = (
        UniqueConstraint("token_hash"),
        UniqueConstraint("recipient_phone_e164", "code_hmac"),
        Index("ix_contract_invitations_contract_created", "contract_id", "created_at"),
        Index(
            "uq_contract_invitations_pending_contract", "contract_id", unique=True,
            postgresql_where=text("status = 'PENDING'"),
        ),
        CheckConstraint(
            "recipient_phone_e164 ~ '^[+][1-9][0-9]{1,14}$'", name="phone_format",
        ),
        CheckConstraint("octet_length(token_hash) = 32", name="token_hash_length"),
        CheckConstraint("octet_length(code_hmac) = 32", name="code_hmac_length"),
        CheckConstraint("expires_at > created_at", name="expiry_order"),
        CheckConstraint(
            "(status = 'ACCEPTED') = (accepted_by_user_id IS NOT NULL) AND "
            "(status = 'ACCEPTED') = (accepted_at IS NOT NULL)",
            name="acceptance_fields",
        ),
        CheckConstraint("(status = 'REVOKED') = (revoked_at IS NOT NULL)", name="revocation_field"),
        CheckConstraint(
            "accepted_at >= created_at AND accepted_at < expires_at", name="acceptance_order",
        ),
        CheckConstraint("revoked_at >= created_at", name="revocation_order"),
    )

    contract_id: Mapped[UUID] = mapped_column(ForeignKey("contracts.id", ondelete="RESTRICT"))
    created_by_user_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), index=True,
    )
    recipient_phone_e164: Mapped[str] = mapped_column(String(16))
    token_hash: Mapped[bytes] = mapped_column(LargeBinary)
    code_hmac: Mapped[bytes] = mapped_column(LargeBinary)
    status: Mapped[InvitationStatus] = mapped_column(
        enum_type(InvitationStatus, name="status", length=16), server_default="PENDING",
    )
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    accepted_by_user_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), index=True,
    )
    accepted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    contract: Mapped[Contract] = relationship()
    created_by: Mapped[User] = relationship(foreign_keys=[created_by_user_id])
    accepted_by: Mapped[User | None] = relationship(foreign_keys=[accepted_by_user_id])


class InvitationRateLimit(UUIDMixin, Base):
    __tablename__ = "invitation_rate_limits"
    __table_args__ = (
        UniqueConstraint("scope", "subject_hmac", "window_start"),
        CheckConstraint("requests_count >= 0", name="nonnegative_count"),
        CheckConstraint("window_end > window_start", name="window_order"),
        CheckConstraint("octet_length(subject_hmac) = 32", name="subject_hmac_length"),
    )

    scope: Mapped[InvitationRateScope] = mapped_column(
        enum_type(InvitationRateScope, name="scope", length=32),
    )
    subject_hmac: Mapped[bytes] = mapped_column(LargeBinary)
    window_start: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    window_end: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    requests_count: Mapped[int] = mapped_column(server_default=text("0"))
