from datetime import datetime
from decimal import Decimal
from uuid import UUID

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.db.mixins import TimestampMixin, UUIDMixin
from app.db.types import enum_type
from app.modules.media.enums import PhotoSource, UploadContext
from app.modules.reviews.enums import Resolution, ReviewOrigin, ReviewStatus, RoundState


class InventoryReview(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "inventory_reviews"
    __table_args__ = (
        UniqueConstraint("inventory_id", "round_number"),
        Index(
            "ix_inventory_reviews_open", "inventory_id", unique=True,
            postgresql_where=text("state = 'OPEN'"),
        ),
        CheckConstraint("round_number > 0", name="positive_round_number"),
        CheckConstraint("submitted_revision >= 1", name="positive_submitted_revision"),
        CheckConstraint(
            "(state = 'OPEN' AND returned_by_user_id IS NULL AND returned_at IS NULL AND "
            "return_reason IS NULL) OR (state = 'RETURNED' AND returned_by_user_id IS NOT NULL "
            "AND returned_at IS NOT NULL AND return_reason IS NOT NULL AND btrim(return_reason) "
            "<> '' AND char_length(return_reason) <= 500)",
            name="return_state",
        ),
    )

    inventory_id: Mapped[UUID] = mapped_column(ForeignKey("inventories.id", ondelete="RESTRICT"))
    round_number: Mapped[int]
    state: Mapped[RoundState] = mapped_column(enum_type(RoundState, name="state"))
    submitted_by_user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    submitted_revision: Mapped[int] = mapped_column(BigInteger)
    submitted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    returned_by_user_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"),
    )
    returned_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    return_reason: Mapped[str | None] = mapped_column(Text)
    rooms_snapshot: Mapped[list[dict]] = mapped_column(JSONB)


class ItemReview(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "item_reviews"
    __table_args__ = (
        UniqueConstraint("review_id", "item_id"),
        UniqueConstraint("id", "review_id"),
        Index("ix_item_reviews_review_status", "review_id", "status"),
        Index("ix_item_reviews_review_room", "review_id", "room_id"),
        CheckConstraint(
            "(origin = 'EXISTING_ITEM' AND baseline IS NOT NULL AND jsonb_typeof(baseline) = "
            "'object') OR (origin = 'TENANT_ADDITION' AND baseline IS NULL AND proposed_changes "
            "IS NOT NULL AND proposed_changes ? 'name' AND proposed_changes ? 'condition')",
            name="baseline_origin",
        ),
        CheckConstraint(
            "(status = 'PENDING' AND origin = 'EXISTING_ITEM' AND tenant_user_id IS NULL AND "
            "tenant_decided_at IS NULL AND tenant_comment IS NULL AND proposed_changes IS NULL) "
            "OR (status <> 'PENDING' AND tenant_user_id IS NOT NULL AND tenant_decided_at IS "
            "NOT NULL AND (origin = 'TENANT_ADDITION' OR (status = 'CONFIRMED' AND resolution "
            "IS NULL AND tenant_comment IS NULL AND proposed_changes IS NULL) OR "
            "(tenant_comment IS NOT NULL AND btrim(tenant_comment) <> '')))",
            name="tenant_position",
        ),
        CheckConstraint(
            "(resolution IS NULL AND status IN ('PENDING', 'CONFIRMED', 'DISPUTED') AND origin "
            "<> 'TENANT_ADDITION' AND owner_user_id IS NULL AND resolved_at IS NULL AND "
            "owner_comment IS NULL) OR (resolution IS NULL AND status = 'DISPUTED' AND origin = "
            "'TENANT_ADDITION' AND owner_user_id IS NULL AND resolved_at IS NULL AND "
            "owner_comment IS NULL) OR (resolution IS NOT NULL AND owner_user_id IS NOT NULL "
            "AND resolved_at IS NOT NULL AND ((resolution = 'ACCEPT_CHANGE' AND status = "
            "'CONFIRMED') OR (resolution = 'KEEP_AS_IS' AND status = 'DISAGREEMENT' AND "
            "owner_comment IS NOT NULL AND btrim(owner_comment) <> '')))",
            name="owner_position",
        ),
        CheckConstraint(
            "char_length(tenant_comment) <= 2000 AND char_length(owner_comment) <= 2000",
            name="comment_length",
        ),
    )

    review_id: Mapped[UUID] = mapped_column(ForeignKey("inventory_reviews.id", ondelete="RESTRICT"))
    item_id: Mapped[UUID]
    room_id: Mapped[UUID]
    origin: Mapped[ReviewOrigin] = mapped_column(enum_type(ReviewOrigin, name="origin"))
    status: Mapped[ReviewStatus] = mapped_column(enum_type(ReviewStatus, name="status"))
    baseline: Mapped[dict | None] = mapped_column(JSONB(none_as_null=True))
    room_snapshot: Mapped[dict] = mapped_column(JSONB)
    tenant_user_id: Mapped[UUID | None] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    tenant_decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    tenant_comment: Mapped[str | None] = mapped_column(Text)
    proposed_changes: Mapped[dict | None] = mapped_column(JSONB(none_as_null=True))
    owner_user_id: Mapped[UUID | None] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    resolution: Mapped[Resolution | None] = mapped_column(enum_type(Resolution, name="resolution"))
    owner_comment: Mapped[str | None] = mapped_column(Text)


class ReviewEvidence(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "review_evidence_files"
    __table_args__ = (
        UniqueConstraint("item_review_id"),
        UniqueConstraint("storage_key"),
        ForeignKeyConstraint(
            ["item_review_id", "review_id"], ["item_reviews.id", "item_reviews.review_id"],
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["id", "storage_key", "context", "review_id"],
            ["media_uploads.media_id", "media_uploads.storage_key", "media_uploads.context",
             "media_uploads.review_id"],
            name="fk_review_evidence_upload",
            ondelete="RESTRICT",
        ),
        CheckConstraint("context IN ('REVIEW_DISPUTE', 'REVIEW_ADDITION')", name="review_context"),
        CheckConstraint("size_bytes > 0", name="positive_size"),
        CheckConstraint("width > 0 AND height > 0", name="positive_dimensions"),
        CheckConstraint("sha256 ~ '^[0-9a-f]{64}$'", name="sha256_format"),
        CheckConstraint(
            "content_type IN ('image/jpeg', 'image/png', 'image/webp')", name="content_type",
        ),
        CheckConstraint("char_length(angle_key) <= 64", name="angle_length"),
        CheckConstraint(
            "(latitude IS NULL AND longitude IS NULL) OR (latitude IS NOT NULL AND longitude IS "
            "NOT NULL AND latitude BETWEEN -90 AND 90 AND longitude BETWEEN -180 AND 180)",
            name="coordinate_pair",
        ),
    )

    item_review_id: Mapped[UUID]
    review_id: Mapped[UUID] = mapped_column(index=True)
    context: Mapped[UploadContext] = mapped_column(String(15))
    uploaded_by_user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    storage_key: Mapped[str] = mapped_column(Text)
    content_type: Mapped[str] = mapped_column(Text)
    size_bytes: Mapped[int] = mapped_column(BigInteger)
    sha256: Mapped[str] = mapped_column(String(64))
    width: Mapped[int]
    height: Mapped[int]
    source: Mapped[PhotoSource] = mapped_column(enum_type(PhotoSource, name="source"))
    captured_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    received_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    angle_key: Mapped[str | None] = mapped_column(Text)
    latitude: Mapped[Decimal | None] = mapped_column(Numeric)
    longitude: Mapped[Decimal | None] = mapped_column(Numeric)
