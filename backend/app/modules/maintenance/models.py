"""Заявки и связанные с ними факты обслуживания имущества."""

from datetime import datetime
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
    String,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.db.mixins import TimestampMixin, UUIDMixin
from app.db.types import enum_type
from app.modules.inventory.enums import ItemCondition
from app.modules.maintenance.enums import (
    EventType,
    MaintenanceStatus,
    ObservationKind,
    OwnerResponse,
    Phase,
    RepairOption,
    ResultKind,
)
from app.modules.media.enums import PhotoSource


class MaintenanceRequest(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "maintenance_requests"
    __table_args__ = (
        CheckConstraint(
            "char_length(btrim(description)) BETWEEN 1 AND 2000 AND char_length(description) <= "
            "2000",
            name="description_length",
        ),
        CheckConstraint(
            "version >= 1",
            name="positive_version",
        ),
        CheckConstraint(
            "(status IN ('DRAFT','CANCELLED')) = (submitted_at IS NULL) AND (submitted_at IS "
            "NULL) = (repair_option IS NULL) AND (submitted_at IS NOT NULL OR owner_response IS "
            "NULL)",
            name="publication",
        ),
        CheckConstraint(
            "(status = 'CANCELLED') = (cancelled_at IS NOT NULL) AND (status = 'CLOSED') = "
            "(closed_at IS NOT NULL) AND (closed_at IS NULL) = (closed_by_user_id IS NULL) AND "
            "(resolved_at IS NULL OR resolved_at >= submitted_at) AND (closed_at IS NULL OR "
            "closed_at >= coalesce(resolved_at, submitted_at))",
            name="transition_dates",
        ),
        CheckConstraint(
            "(status <> 'OPEN' OR (repair_option = 'NOTIFY_OWNER' AND (owner_response IS NULL OR "
            "owner_response = 'NOT_MY_CASE'))) AND (repair_option IS DISTINCT FROM 'RECORD_ONLY' "
            "OR status = 'CLOSED') AND (status NOT IN ('IN_PROGRESS','RESOLVED','CLOSED') OR "
            "repair_option <> 'NOTIFY_OWNER' OR (owner_response IS NOT NULL AND owner_response "
            "IN ('CALL_TECHNICIAN','SELF_REPAIR_COMPENSATED')))",
            name="option_state",
        ),
        CheckConstraint(
            "NOT is_urgent OR ((repair_option IS NULL OR repair_option = 'NOTIFY_OWNER') AND "
            "owner_response IS DISTINCT FROM 'SELF_REPAIR_COMPENSATED')",
            name="urgent",
        ),
        CheckConstraint(
            "(status IN ('RESOLVED','CLOSED')) = (result_kind IS NOT NULL) AND (repair_option IS "
            "NOT DISTINCT FROM 'RECORD_ONLY') = (result_kind IS NOT DISTINCT FROM "
            "'RECORDED_ONLY') AND (result_kind IS NOT NULL AND result_kind <> 'RECORDED_ONLY') = "
            "(resolved_at IS NOT NULL) AND (resolved_at IS NULL) = (resolved_by_user_id IS NULL) "
            "AND (resolved_at IS NULL) = (result_condition IS NULL) AND (resolved_at IS NULL) = "
            "(resolution_text IS NULL) AND (resolution_text IS NULL OR (btrim(resolution_text) "
            "<> '' AND char_length(resolution_text) <= 2000))",
            name="result_state",
        ),
        UniqueConstraint("id", "inventory_item_id"),
        Index(
            "ix_maintenance_requests_inventory_item_id_order",
            "inventory_item_id", "created_at", "id",
        ),
        Index(
            "ix_maintenance_requests_created_by_user_id_order",
            "created_by_user_id", "status",
        ),
        Index(
            "ix_maintenance_requests_status_order",
            "status", "created_at", "id",
        ),
    )

    inventory_item_id: Mapped[UUID] = mapped_column(
        ForeignKey("inventory_items.id", ondelete="RESTRICT"),
    )
    move_in_revision_id: Mapped[UUID] = mapped_column(
        ForeignKey("act_revisions.id", ondelete="RESTRICT"),
    )
    created_by_user_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"),
    )
    description: Mapped[str] = mapped_column(Text)
    reported_condition: Mapped[ItemCondition | None] = mapped_column(
        enum_type(ItemCondition, name="reported_condition"),
    )
    is_urgent: Mapped[bool] = mapped_column(Boolean, server_default=text("false"))
    status: Mapped[MaintenanceStatus] = mapped_column(
        enum_type(MaintenanceStatus, name="status"),
    )
    repair_option: Mapped[RepairOption | None] = mapped_column(
        enum_type(RepairOption, name="repair_option"),
    )
    owner_response: Mapped[OwnerResponse | None] = mapped_column(
        enum_type(OwnerResponse, name="owner_response"),
    )
    result_kind: Mapped[ResultKind | None] = mapped_column(
        enum_type(ResultKind, name="result_kind"),
    )
    result_condition: Mapped[ItemCondition | None] = mapped_column(
        enum_type(ItemCondition, name="result_condition"),
    )
    resolution_text: Mapped[str | None] = mapped_column(Text)
    version: Mapped[int] = mapped_column(BigInteger, server_default=text("1"))
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    cancelled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    resolved_by_user_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"),
    )
    closed_by_user_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"),
    )


class MaintenanceEvent(UUIDMixin, Base):
    __tablename__ = "maintenance_events"
    __table_args__ = (
        CheckConstraint(
            "request_version >= 1 AND (request_version = 1) = (event_type = 'CREATED') AND "
            "(from_status IS NULL) = (event_type = 'CREATED')",
            name="positive_version",
        ),
        CheckConstraint(
            "comment IS NULL OR (btrim(comment) <> '' AND char_length(comment) <= 2000)",
            name="comment_length",
        ),
        CheckConstraint(
            "jsonb_typeof(payload) = 'object'",
            name="payload_object",
        ),
        UniqueConstraint("request_id", "request_version"),
        UniqueConstraint("id", "request_id", "actor_id"),
        Index(
            "ix_maintenance_events_request_id_order",
            "request_id", "created_at", "id",
        ),
        Index(
            "ix_maintenance_events_created_at_order",
            "created_at", "id",
        ),
    )

    request_id: Mapped[UUID] = mapped_column(
        ForeignKey("maintenance_requests.id", ondelete="RESTRICT"),
    )
    actor_id: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    request_version: Mapped[int] = mapped_column(BigInteger)
    event_type: Mapped[EventType] = mapped_column(enum_type(EventType, name="event_type"))
    from_status: Mapped[MaintenanceStatus | None] = mapped_column(
        enum_type(MaintenanceStatus, name="from_status"),
    )
    to_status: Mapped[MaintenanceStatus] = mapped_column(
        enum_type(MaintenanceStatus, name="to_status"),
    )
    comment: Mapped[str | None] = mapped_column(Text)
    payload: Mapped[dict] = mapped_column(JSONB)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class MaintenancePhoto(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "maintenance_photos"
    __table_args__ = (
        CheckConstraint(
            "(phase = 'BEFORE' AND context = 'MAINT_BEFORE') OR (phase = 'AFTER' AND context = "
            "'MAINT_AFTER')",
            name="photo_phase",
        ),
        CheckConstraint(
            "width > 0 AND height > 0 AND size_bytes > 0",
            name="dimensions",
        ),
        CheckConstraint(
            "sha256 ~ '^[0-9a-f]{64}$'",
            name="sha256_format",
        ),
        CheckConstraint(
            "content_type IN ('image/jpeg','image/png','image/webp')",
            name="content_type",
        ),
        CheckConstraint(
            "char_length(angle_key) <= 64",
            name="angle_length",
        ),
        UniqueConstraint("storage_key"),
        ForeignKeyConstraint(
            ["id", "storage_key", "context", "request_id"],
            [
                "media_uploads.media_id",
                "media_uploads.storage_key",
                "media_uploads.context",
                "media_uploads.maintenance_request_id",
            ],
            name="fk_maintenance_photos_upload", ondelete="RESTRICT",
        ),
        Index(
            "ix_maintenance_photos_request_id_order",
            "request_id", "received_at", "id",
        ),
    )

    request_id: Mapped[UUID] = mapped_column(
        ForeignKey("maintenance_requests.id", ondelete="RESTRICT"),
    )
    uploaded_by_user_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"),
    )
    phase: Mapped[Phase] = mapped_column(enum_type(Phase, name="phase"))
    context: Mapped[str] = mapped_column(String(15))
    storage_key: Mapped[str] = mapped_column(Text)
    content_type: Mapped[str] = mapped_column(Text)
    size_bytes: Mapped[int] = mapped_column(BigInteger)
    sha256: Mapped[str] = mapped_column(String(64))
    width: Mapped[int] = mapped_column(Integer)
    height: Mapped[int] = mapped_column(Integer)
    source: Mapped[PhotoSource] = mapped_column(enum_type(PhotoSource, name="source"))
    captured_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    received_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    angle_key: Mapped[str | None] = mapped_column(Text)


class ItemObservation(UUIDMixin, Base):
    __tablename__ = "item_observations"
    __table_args__ = (
        CheckConstraint(
            "kind <> 'REPAIR_RESULT' OR condition IS NOT NULL",
            name="repair_condition",
        ),
        CheckConstraint(
            "btrim(note) <> '' AND char_length(note) <= 2000",
            name="note_length",
        ),
        CheckConstraint(
            "(move_out_revision_id IS NULL AND ((kind IN ('ISSUE_REPORTED','REPAIR_RESULT') "
            "AND maintenance_request_id IS NOT NULL AND event_id IS NOT NULL AND "
            "inspection_id IS NULL AND inspection_event_id IS NULL) OR (kind = "
            "'INSPECTION_RESULT' AND inspection_id IS NOT NULL AND inspection_event_id IS NOT "
            "NULL AND maintenance_request_id IS NULL AND event_id IS NULL AND condition IS "
            "NOT NULL))) OR (kind = 'MOVE_OUT' AND move_out_revision_id IS NOT NULL AND "
            "maintenance_request_id IS NULL AND event_id IS NULL AND inspection_id IS NULL "
            "AND inspection_event_id IS NULL)",
            name="observation_source",
        ),
        UniqueConstraint("move_out_revision_id", "inventory_item_id", name="uq_move_out_item"),
        UniqueConstraint("inspection_id", "inventory_item_id", "kind",
                         name="uq_observation_inspection"),
        ForeignKeyConstraint(
            ["inspection_event_id", "inspection_id", "reported_by_user_id"],
            ["inspection_events.id", "inspection_events.inspection_id",
             "inspection_events.actor_id"],
            name="fk_observation_inspection_event", ondelete="RESTRICT",
        ),
        UniqueConstraint("event_id"),
        UniqueConstraint("maintenance_request_id", "kind"),
        ForeignKeyConstraint(
            ["maintenance_request_id", "inventory_item_id"],
            [
                "maintenance_requests.id",
                "maintenance_requests.inventory_item_id",
            ],
            name="fk_observation_request_item", ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["event_id", "maintenance_request_id", "reported_by_user_id"],
            [
                "maintenance_events.id",
                "maintenance_events.request_id",
                "maintenance_events.actor_id",
            ],
            name="fk_observation_event_actor", ondelete="RESTRICT",
        ),
        Index(
            "ix_item_observations_inventory_item_id_order",
            "inventory_item_id", "observed_at", "id",
        ),
    )

    inventory_item_id: Mapped[UUID] = mapped_column(
        ForeignKey("inventory_items.id", ondelete="RESTRICT"),
    )
    maintenance_request_id: Mapped[UUID | None]
    event_id: Mapped[UUID | None]
    inspection_id: Mapped[UUID | None]
    move_out_revision_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("act_revisions.id", name="fk_move_out_item", ondelete="RESTRICT"),
    )
    inspection_event_id: Mapped[UUID | None]
    reported_by_user_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"),
    )
    kind: Mapped[ObservationKind] = mapped_column(enum_type(ObservationKind, name="kind"))
    condition: Mapped[ItemCondition | None] = mapped_column(
        enum_type(ItemCondition, name="condition"),
    )
    note: Mapped[str] = mapped_column(Text)
    observed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(),
    )
