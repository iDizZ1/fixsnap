"""Неизменяемые редакции актов, история подписей и отдельные OTP-запросы."""

from datetime import datetime
from uuid import UUID

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    LargeBinary,
    String,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.db.mixins import TimestampMixin, UUIDMixin
from app.db.types import enum_type
from app.modules.acts.enums import ActKind, ActRevisionState
from app.modules.auth.enums import DeliveryStatus
from app.modules.contracts.enums import ContractRole


class Act(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "acts"
    __table_args__ = (UniqueConstraint("contract_id", "kind"),)

    contract_id: Mapped[UUID] = mapped_column(ForeignKey("contracts.id", ondelete="RESTRICT"))
    kind: Mapped[ActKind] = mapped_column(enum_type(ActKind, name="kind"))


class ActRevision(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "act_revisions"
    __table_args__ = (
        UniqueConstraint("act_id", "revision_number"),
        Index(
            "uq_act_revisions_current", "act_id", unique=True,
            postgresql_where=text("state IN ('PREPARED', 'SIGNED')"),
        ),
        CheckConstraint("revision_number > 0", name="positive_number"),
        CheckConstraint("inventory_revision >= 1", name="positive_inventory_revision"),
        CheckConstraint("sha256 ~ '^[0-9a-f]{64}$'", name="sha256_format"),
        CheckConstraint("jsonb_typeof(snapshot) = 'object'", name="snapshot_object"),
        CheckConstraint(
            "(state = 'SIGNED' AND signed_at IS NOT NULL AND "
            "finalized_inventory_revision IS NOT NULL AND "
            "finalized_inventory_revision > inventory_revision AND superseded_at IS NULL) OR "
            "(state = 'SUPERSEDED' AND superseded_at IS NOT NULL AND signed_at IS NULL AND "
            "finalized_inventory_revision IS NULL) OR "
            "(state = 'PREPARED' AND signed_at IS NULL AND superseded_at IS NULL AND "
            "finalized_inventory_revision IS NULL)",
            name="revision_state",
        ),
    )

    act_id: Mapped[UUID] = mapped_column(ForeignKey("acts.id", ondelete="RESTRICT"))
    review_id: Mapped[UUID] = mapped_column(
        ForeignKey("inventory_reviews.id", ondelete="RESTRICT"), index=True,
    )
    revision_number: Mapped[int]
    inventory_revision: Mapped[int] = mapped_column(BigInteger)
    sha256: Mapped[str] = mapped_column(String(64))
    snapshot: Mapped[dict] = mapped_column(JSONB)
    state: Mapped[ActRevisionState] = mapped_column(enum_type(ActRevisionState, name="state"))
    signed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    superseded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    finalized_inventory_revision: Mapped[int | None] = mapped_column(BigInteger)


class SignatureChallenge(UUIDMixin, Base):
    __tablename__ = "act_signature_challenges"
    __table_args__ = (
        UniqueConstraint("id", "revision_id", "actor_id"),
        Index("ix_act_signature_challenges_actor_created", "actor_id", "created_at"),
        Index(
            "uq_act_signature_challenges_open", "revision_id", "actor_id", unique=True,
            postgresql_where=text("consumed_at IS NULL AND invalidated_at IS NULL"),
        ),
        CheckConstraint("octet_length(code_hmac) = 32", name="code_hmac_length"),
        CheckConstraint("expires_at > created_at", name="valid_expiry"),
        CheckConstraint("max_attempts > 0", name="positive_max_attempts"),
        CheckConstraint("attempts_used BETWEEN 0 AND max_attempts", name="valid_attempts"),
        CheckConstraint("consumed_at IS NULL OR invalidated_at IS NULL", name="single_close"),
        CheckConstraint("consumed_at IS NULL OR delivery_status = 'SENT'", name="consumed_sent"),
    )

    revision_id: Mapped[UUID] = mapped_column(ForeignKey("act_revisions.id", ondelete="RESTRICT"))
    actor_id: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    code_hmac: Mapped[bytes] = mapped_column(LargeBinary)
    delivery_status: Mapped[DeliveryStatus] = mapped_column(
        enum_type(DeliveryStatus, name="delivery_status", length=16),
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    attempts_used: Mapped[int] = mapped_column(server_default=text("0"), default=0)
    max_attempts: Mapped[int]
    consumed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    invalidated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class ActSignature(UUIDMixin, Base):
    __tablename__ = "act_signatures"
    __table_args__ = (
        UniqueConstraint("challenge_id"),
        ForeignKeyConstraint(
            ["challenge_id", "revision_id", "user_id"],
            ["act_signature_challenges.id", "act_signature_challenges.revision_id",
             "act_signature_challenges.actor_id"],
            ondelete="RESTRICT",
        ),
        Index("ix_act_signatures_revision_id", "revision_id"),
        Index(
            "uq_act_signatures_active_role", "revision_id", "role", unique=True,
            postgresql_where=text("revoked_at IS NULL"),
        ),
        Index(
            "uq_act_signatures_active_user", "revision_id", "user_id", unique=True,
            postgresql_where=text("revoked_at IS NULL"),
        ),
        CheckConstraint("revoked_at >= signed_at", name="revocation_order"),
    )

    revision_id: Mapped[UUID] = mapped_column(ForeignKey("act_revisions.id", ondelete="RESTRICT"))
    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    role: Mapped[ContractRole] = mapped_column(enum_type(ContractRole, name="role"))
    challenge_id: Mapped[UUID]
    signed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
