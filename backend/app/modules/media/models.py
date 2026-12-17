from datetime import datetime
from decimal import Decimal
from uuid import UUID

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.db.mixins import TimestampMixin, UUIDMixin
from app.db.types import enum_type
from app.modules.media.enums import (
    PhotoSource,
    TargetKind,
    UploadContext,
    UploadState,
    WriteOutcome,
)


class MediaUpload(UUIDMixin, TimestampMixin, Base):
    """Долговременный журнал единственной попытки записи по ключу."""

    __tablename__ = "media_uploads"
    __table_args__ = (
        UniqueConstraint("actor_id", "client_upload_id"),
        UniqueConstraint("storage_key"),
        UniqueConstraint("media_id"),
        UniqueConstraint("media_id", "storage_key"),
        UniqueConstraint("media_id", "storage_key", "context", "review_id",
                         name="uq_media_uploads_review_result"),
        UniqueConstraint("media_id", "storage_key", "context", name="uq_media_uploads_context"),
        UniqueConstraint(
            "media_id", "storage_key", "context", "maintenance_request_id",
            name="uq_media_uploads_maintenance",
        ),
        ForeignKeyConstraint(
            ["inspection_task_id", "inspection_id"], ["inspection_tasks.id",
                                                      "inspection_tasks.inspection_id"],
            name="fk_media_inspection_task", ondelete="RESTRICT", use_alter=True,
        ),
        UniqueConstraint(
            "media_id", "storage_key", "context", "inspection_id", "inspection_task_id",
            name="uq_media_inspection",
        ),
        UniqueConstraint(
            "media_id", "storage_key", "context", "checkout_id", "checkout_task_id",
            "capture_generation", name="uq_checkout_upload",
        ),
        ForeignKeyConstraint(
            ["checkout_task_id", "checkout_id"],
            ["checkout_tasks.id", "checkout_tasks.checkout_id"],
            name="fk_upload_checkout", ondelete="RESTRICT", use_alter=True,
        ),
        ForeignKeyConstraint(
            ["checkout_finding_id", "checkout_id", "checkout_task_id", "capture_generation"],
            ["checkout_findings.id", "checkout_findings.checkout_id",
             "checkout_findings.task_id", "checkout_findings.capture_generation"],
            name="fk_upload_finding", ondelete="RESTRICT", use_alter=True,
        ),
        Index("ix_media_checkout", "checkout_id", "state"),
        Index("ix_media_inspection", "context", "state", "inspection_id"),
        CheckConstraint(
            "(checkout_id IS NULL AND checkout_task_id IS NULL AND checkout_finding_id IS "
            "NULL AND capture_generation IS NULL AND ((inspection_id IS NULL AND "
            "inspection_task_id IS NULL AND ((maintenance_request_id IS NULL AND ((context = "
            "'ORIGINAL' AND review_id IS NULL AND reserved_item_id IS NULL) OR (context = "
            "'REVIEW_DISPUTE' AND target_kind = 'ITEM' AND review_id IS NOT NULL AND "
            "reserved_item_id IS NULL) OR (context = 'REVIEW_ADDITION' AND target_kind = "
            "'ROOM' AND review_id IS NOT NULL AND reserved_item_id IS NOT NULL))) OR (context "
            "IN ('MAINT_BEFORE','MAINT_AFTER') AND target_kind = 'ITEM' AND "
            "maintenance_request_id IS NOT NULL AND review_id IS NULL AND reserved_item_id IS "
            "NULL))) OR (context = 'INSPECTION' AND inspection_id IS NOT NULL AND "
            "inspection_task_id IS NOT NULL AND review_id IS NULL AND reserved_item_id IS "
            "NULL AND maintenance_request_id IS NULL))) OR (checkout_id IS NOT NULL AND "
            "checkout_task_id IS NOT NULL AND capture_generation IS NOT NULL AND "
            "capture_generation > 0 AND inspection_id IS NULL AND inspection_task_id IS NULL "
            "AND review_id IS NULL AND reserved_item_id IS NULL AND maintenance_request_id IS "
            "NULL AND ((context = 'CHECK_CAPTURE' AND checkout_finding_id IS NULL) OR "
            "(context = 'CHECK_EVIDENCE' AND checkout_finding_id IS NOT NULL)))",
            name="context_target",
        ),
        Index("ix_media_uploads_state_lease", "state", "lease_until"),
        Index("ix_media_uploads_state_cleanup", "state", "next_cleanup_at"),
        Index("ix_media_uploads_contract_state", "contract_id", "state"),
        CheckConstraint("reserved_size_bytes > 0", name="positive_reserved_size"),
        CheckConstraint("expected_sha256 ~ '^[0-9a-f]{64}$'", name="expected_sha256_format"),
        CheckConstraint("request_hash ~ '^[0-9a-f]{64}$'", name="request_hash_format"),
        CheckConstraint(
            "result_revision IS NULL OR result_revision >= 1",
            name="positive_result_revision",
        ),
        CheckConstraint("cleanup_attempts >= 0", name="nonnegative_cleanup_attempts"),
        CheckConstraint(
            "state <> 'READY' OR (result_revision IS NOT NULL AND write_outcome = "
            "'CONFIRMED' AND next_cleanup_at IS NULL AND cleanup_claim_id IS NULL AND "
            "lease_until IS NULL AND NOT cleanup_blocked)",
            name="ready_result"),
        CheckConstraint("state <> 'PENDING' OR lease_until IS NOT NULL", name="pending_lease"),
    )

    actor_id: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    client_upload_id: Mapped[UUID]
    context: Mapped[UploadContext] = mapped_column(
        String(15), server_default=text("'ORIGINAL'"),
    )
    review_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("inventory_reviews.id", ondelete="RESTRICT"), index=True,
    )
    maintenance_request_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("maintenance_requests.id", ondelete="RESTRICT"), index=True,
    )
    inspection_id: Mapped[UUID | None]
    checkout_id: Mapped[UUID | None]
    checkout_task_id: Mapped[UUID | None]
    checkout_finding_id: Mapped[UUID | None]
    capture_generation: Mapped[int | None]
    inspection_task_id: Mapped[UUID | None]
    reserved_item_id: Mapped[UUID | None]
    target_kind: Mapped[TargetKind] = mapped_column(enum_type(TargetKind, name="target_kind"))
    target_id: Mapped[UUID]
    contract_id: Mapped[UUID] = mapped_column(ForeignKey("contracts.id", ondelete="RESTRICT"))
    request_hash: Mapped[str] = mapped_column(String(64))
    storage_key: Mapped[str] = mapped_column(Text)
    media_id: Mapped[UUID]
    state: Mapped[UploadState] = mapped_column(enum_type(UploadState, name="state"))
    # Для MAINT хранится версия заявки, для остальных контекстов — ревизия описи.
    result_revision: Mapped[int | None] = mapped_column(BigInteger)
    reserved_size_bytes: Mapped[int] = mapped_column(BigInteger)
    expected_sha256: Mapped[str] = mapped_column(String(64))
    write_outcome: Mapped[WriteOutcome] = mapped_column(
        enum_type(WriteOutcome, name="write_outcome"),
    )
    attempt_token: Mapped[UUID]
    cleanup_claim_id: Mapped[UUID | None]
    cleanup_blocked: Mapped[bool] = mapped_column(Boolean, server_default=text("false"))
    lease_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    next_cleanup_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    cleanup_attempts: Mapped[int] = mapped_column(Integer, server_default=text("0"))


class MediaFile(UUIDMixin, TimestampMixin, Base):
    """Активная фотография, прикреплённая ровно к одной цели."""

    __tablename__ = "media_files"
    __table_args__ = (
        UniqueConstraint("storage_key"),
        CheckConstraint("upload_context = 'ORIGINAL'", name="original_context"),
        ForeignKeyConstraint(
            ["id", "storage_key", "upload_context"],
            ["media_uploads.media_id", "media_uploads.storage_key", "media_uploads.context"],
            name="fk_media_files_id_storage_key_media_uploads",
            ondelete="RESTRICT",
        ),
        Index("ix_media_files_room_received", "inventory_room_id", "received_at", "id"),
        Index("ix_media_files_item_received", "inventory_item_id", "received_at", "id"),
        CheckConstraint(
            "(inventory_room_id IS NOT NULL) <> (inventory_item_id IS NOT NULL)",
            name="one_target",
        ),
        CheckConstraint("size_bytes > 0", name="positive_size"),
        CheckConstraint("width > 0 AND height > 0", name="positive_dimensions"),
        CheckConstraint("sha256 ~ '^[0-9a-f]{64}$'", name="sha256_format"),
        CheckConstraint(
            "content_type IN ('image/jpeg', 'image/png', 'image/webp')",
            name="content_type",
        ),
        CheckConstraint("char_length(angle_key) <= 64", name="angle_length"),
        CheckConstraint(
            "(latitude IS NULL AND longitude IS NULL) OR (latitude IS NOT NULL AND longitude "
            "IS NOT NULL AND latitude BETWEEN -90 AND 90 AND longitude BETWEEN -180 AND 180)",
            name="coordinate_pair"),
    )

    upload_context: Mapped[str] = mapped_column(String(15), server_default=text("'ORIGINAL'"))
    inventory_room_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("inventory_rooms.id", ondelete="RESTRICT"),
    )
    inventory_item_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("inventory_items.id", ondelete="RESTRICT"),
    )
    uploaded_by_user_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), index=True,
    )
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
