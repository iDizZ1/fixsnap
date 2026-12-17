import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB

from app.db.base import Base
from app.db.mixins import TimestampMixin, UUIDMixin
from app.db.types import enum_type
from app.modules.inspections import enums


class Inspection(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "inspections"
    __table_args__ = (
        sa.Index(
            "uq_inspections_open", "contract_id",
            unique=True,
            postgresql_where=sa.text("status IN ('REQUESTED','IN_PROGRESS','SUBMITTED')"),
        ),
        sa.Index(
            "ix_inspections_contract", "contract_id", "requested_at", "id",
        ),
        sa.Index(
            "ix_inspections_assigned", "assigned_to_user_id",
        ),
        sa.CheckConstraint(
            "version > 0 AND submission_number >= 0 AND requested_by_user_id <> "
            "assigned_to_user_id",
            name="version",
        ),
        sa.CheckConstraint(
            "(submission_number = 0) = (submitted_at IS NULL) AND (status NOT IN "
            "('SUBMITTED','COMPLETED') OR submitted_at IS NOT NULL) AND (status NOT IN "
            "('IN_PROGRESS','SUBMITTED','COMPLETED') OR started_at IS NOT NULL) AND (status "
            "<> 'REQUESTED' OR (started_at IS NULL AND submitted_at IS NULL))",
            name="submission",
        ),
        sa.CheckConstraint(
            "move_in_sha256 ~ '^[0-9a-f]{64}$' AND btrim(deadline_timezone) <> '' AND "
            "(report_sha256 IS NULL OR report_sha256 ~ '^[0-9a-f]{64}$')",
            name="hash",
        ),
        sa.CheckConstraint(
            "(status = 'COMPLETED') = (completed_at IS NOT NULL) AND (status = 'COMPLETED') "
            "= (completed_by_user_id IS NOT NULL) AND (status = 'COMPLETED') = "
            "(report_snapshot IS NOT NULL) AND (status = 'COMPLETED') = (report_sha256 IS "
            "NOT NULL) AND (report_snapshot IS NULL OR jsonb_typeof(report_snapshot) = "
            "'object')",
            name="report",
        ),
        sa.CheckConstraint(
            "(status = 'CANCELLED') = (cancelled_at IS NOT NULL) AND (status = 'CANCELLED') "
            "= (cancelled_by_user_id IS NOT NULL) AND (status = 'CANCELLED') = "
            "(cancel_reason IS NOT NULL) AND (cancel_reason IS NULL OR btrim(cancel_reason) "
            "<> '')",
            name="cancel",
        ),
    )

    contract_id = sa.Column(
        sa.Uuid(), sa.ForeignKey("contracts.id", ondelete="RESTRICT"),
        nullable=False,
    )
    inventory_id = sa.Column(
        sa.Uuid(), sa.ForeignKey("inventories.id", ondelete="RESTRICT"),
        nullable=False,
    )
    move_in_revision_id = sa.Column(
        sa.Uuid(), sa.ForeignKey("act_revisions.id", ondelete="RESTRICT"),
        nullable=False,
    )
    move_in_sha256 = sa.Column(
        sa.String(64),
        nullable=False,
    )
    requested_by_user_id = sa.Column(
        sa.Uuid(), sa.ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
    )
    assigned_to_user_id = sa.Column(
        sa.Uuid(), sa.ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
    )
    status = sa.Column(
        enum_type(enums.InspectionStatus, name="status"),
        nullable=False,
    )
    version = sa.Column(
        sa.BigInteger,
        nullable=False,
    )
    comment = sa.Column(
        sa.Text,
        nullable=True,
    )
    due_on = sa.Column(
        sa.Date,
        nullable=False,
    )
    deadline_timezone = sa.Column(
        sa.Text,
        nullable=False,
    )
    requested_at = sa.Column(
        sa.DateTime(timezone=True),
        nullable=False,
    )
    started_at = sa.Column(
        sa.DateTime(timezone=True),
        nullable=True,
    )
    submission_number = sa.Column(
        sa.Integer,
        nullable=False,
    )
    submitted_at = sa.Column(
        sa.DateTime(timezone=True),
        nullable=True,
    )
    completed_by_user_id = sa.Column(
        sa.Uuid(), sa.ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=True,
    )
    completed_at = sa.Column(
        sa.DateTime(timezone=True),
        nullable=True,
    )
    cancelled_by_user_id = sa.Column(
        sa.Uuid(), sa.ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=True,
    )
    cancelled_at = sa.Column(
        sa.DateTime(timezone=True),
        nullable=True,
    )
    cancel_reason = sa.Column(
        sa.Text,
        nullable=True,
    )
    report_snapshot = sa.Column(
        JSONB(none_as_null=True),
        nullable=True,
    )
    report_sha256 = sa.Column(
        sa.String(64),
        nullable=True,
    )


class InspectionRoom(UUIDMixin, Base):
    created_at = sa.Column(sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now())
    __tablename__ = "inspection_rooms"
    __table_args__ = (
        sa.CheckConstraint(
            "sort_order >= 0",
            name="position",
        ),
        sa.UniqueConstraint("inspection_id", "inventory_room_id"),
        sa.UniqueConstraint("id", "inspection_id"),
    )

    inspection_id = sa.Column(
        sa.Uuid(), sa.ForeignKey("inspections.id", ondelete="RESTRICT"),
        nullable=False,
    )
    inventory_room_id = sa.Column(
        sa.Uuid(), sa.ForeignKey("inventory_rooms.id", ondelete="RESTRICT"),
        nullable=False,
    )
    room_snapshot = sa.Column(
        JSONB(none_as_null=True),
        nullable=False,
    )
    sort_order = sa.Column(
        sa.Integer,
        nullable=False,
    )


class InspectionTask(UUIDMixin, Base):
    created_at = sa.Column(sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now())
    __tablename__ = "inspection_tasks"
    __table_args__ = (
        sa.Index(
            "uq_inspection_tasks_original", "inspection_id", "original_media_id",
            unique=True,
            postgresql_where=sa.text("original_media_id IS NOT NULL"),
        ),
        sa.Index(
            "uq_inspection_tasks_evidence", "inspection_id", "review_evidence_id",
            unique=True,
            postgresql_where=sa.text("review_evidence_id IS NOT NULL"),
        ),
        sa.Index(
            "uq_inspection_tasks_missing", "inspection_id", "inventory_item_id",
            unique=True,
            postgresql_where=sa.text("kind = 'NO_BASELINE'"),
        ),
        sa.CheckConstraint(
            "sort_order >= 0",
            name="position",
        ),
        sa.CheckConstraint(
            "(kind = 'REFERENCE' AND num_nonnulls(original_media_id, review_evidence_id) = 1 "
            "AND baseline_sha256 IS NOT NULL AND baseline_sha256 ~ '^[0-9a-f]{64}$' AND "
            "baseline_photo_snapshot IS NOT NULL AND (review_evidence_id IS NULL OR "
            "inventory_item_id IS NOT NULL)) OR (kind = 'NO_BASELINE' AND inventory_item_id "
            "IS NOT NULL AND num_nonnulls(original_media_id, review_evidence_id, "
            "baseline_sha256, baseline_photo_snapshot) = 0)",
            name="baseline",
        ),
        sa.UniqueConstraint("inspection_id", "sort_order"),
        sa.UniqueConstraint("id", "inspection_id"),
        sa.ForeignKeyConstraint(
            ["inspection_room_id", "inspection_id"],
            [
                "inspection_rooms.id",
                "inspection_rooms.inspection_id",
            ],
            name="fk_inspection_tasks_room", ondelete="RESTRICT",
        ),
    )

    inspection_id = sa.Column(
        sa.Uuid(), sa.ForeignKey("inspections.id", ondelete="RESTRICT"),
        nullable=False,
    )
    inspection_room_id = sa.Column(
        sa.Uuid,
        nullable=False,
    )
    inventory_item_id = sa.Column(
        sa.Uuid(), sa.ForeignKey("inventory_items.id", ondelete="RESTRICT"),
        nullable=True,
    )
    kind = sa.Column(
        enum_type(enums.TaskKind, name="kind"),
        nullable=False,
    )
    original_media_id = sa.Column(
        sa.Uuid(), sa.ForeignKey("media_files.id", ondelete="RESTRICT"),
        nullable=True,
    )
    review_evidence_id = sa.Column(
        sa.Uuid(), sa.ForeignKey("review_evidence_files.id", ondelete="RESTRICT"),
        nullable=True,
    )
    baseline_sha256 = sa.Column(
        sa.String(64),
        nullable=True,
    )
    baseline_photo_snapshot = sa.Column(
        JSONB(none_as_null=True),
        nullable=True,
    )
    target_snapshot = sa.Column(
        JSONB(none_as_null=True),
        nullable=False,
    )
    angle_key = sa.Column(
        sa.Text,
        nullable=True,
    )
    sort_order = sa.Column(
        sa.Integer,
        nullable=False,
    )


class InspectionEvent(UUIDMixin, Base):
    created_at = sa.Column(sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now())
    __tablename__ = "inspection_events"
    __table_args__ = (
        sa.CheckConstraint(
            "inspection_version > 0",
            name="version",
        ),
        sa.UniqueConstraint("inspection_id", "inspection_version"),
        sa.UniqueConstraint("id", "inspection_id", "actor_id"),
    )

    inspection_id = sa.Column(
        sa.Uuid(), sa.ForeignKey("inspections.id", ondelete="RESTRICT"),
        nullable=False,
    )
    actor_id = sa.Column(
        sa.Uuid(), sa.ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
    )
    event_type = sa.Column(
        enum_type(enums.EventType, name="event_type"),
        nullable=False,
    )
    inspection_version = sa.Column(
        sa.BigInteger,
        nullable=False,
    )
    payload = sa.Column(
        JSONB(none_as_null=True),
        nullable=False,
    )
    occurred_at = sa.Column(
        sa.DateTime(timezone=True),
        nullable=False,
    )


class InspectionPhoto(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "inspection_photos"
    __table_args__ = (
        sa.Index(
            "uq_inspection_photos_current", "task_id",
            unique=True,
            postgresql_where=sa.text("superseded_at IS NULL"),
        ),
        sa.Index(
            "ix_inspection_photos_inspection", "inspection_id",
        ),
        sa.CheckConstraint(
            "upload_context = 'INSPECTION' AND source = 'CAMERA' AND size_bytes > 0 AND "
            "width > 0 AND height > 0 AND sha256 ~ '^[0-9a-f]{64}$' AND content_type IN "
            "('image/jpeg','image/png','image/webp')",
            name="file",
        ),
        sa.CheckConstraint(
            "(latitude IS NULL) = (longitude IS NULL) AND (latitude IS NULL OR (latitude "
            "BETWEEN -90 AND 90 AND longitude BETWEEN -180 AND 180))",
            name="coordinates",
        ),
        sa.CheckConstraint(
            "(sealed_at IS NULL OR sealed_at >= received_at) AND (superseded_at IS NULL OR "
            "(sealed_at IS NOT NULL AND superseded_at >= sealed_at))",
            name="sealed",
        ),
        sa.CheckConstraint(
            "(comparison_status = 'PENDING') = (assessed_at IS NULL) AND (assessed_at IS "
            "NULL) = (assessed_by_user_id IS NULL) AND ((assessed_at IS NULL AND "
            "assessment_note IS NULL) OR (sealed_at IS NOT NULL AND assessed_at >= "
            "sealed_at)) AND (comparison_status NOT IN ('CURRENT_ONLY','NOT_COMPARABLE') OR "
            "(assessment_note IS NOT NULL AND btrim(assessment_note) <> ''))",
            name="assessment",
        ),
        sa.UniqueConstraint("storage_key"),
        sa.UniqueConstraint("id", "inspection_id"),
        sa.ForeignKeyConstraint(
            ["task_id", "inspection_id"],
            [
                "inspection_tasks.id",
                "inspection_tasks.inspection_id",
            ],
            name="fk_inspection_photos_task", ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["id", "storage_key", "upload_context", "inspection_id", "task_id"],
            [
                "media_uploads.media_id",
                "media_uploads.storage_key",
                "media_uploads.context",
                "media_uploads.inspection_id",
                "media_uploads.inspection_task_id",
            ],
            name="fk_inspection_photos_upload", ondelete="RESTRICT",
        ),
    )

    inspection_id = sa.Column(
        sa.Uuid,
        nullable=False,
    )
    task_id = sa.Column(
        sa.Uuid,
        nullable=False,
    )
    upload_context = sa.Column(
        sa.String(15),
        nullable=False,
    )
    uploaded_by_user_id = sa.Column(
        sa.Uuid(), sa.ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
    )
    storage_key = sa.Column(
        sa.Text,
        nullable=False,
    )
    content_type = sa.Column(
        sa.Text,
        nullable=False,
    )
    size_bytes = sa.Column(
        sa.BigInteger,
        nullable=False,
    )
    sha256 = sa.Column(
        sa.String(64),
        nullable=False,
    )
    width = sa.Column(
        sa.Integer,
        nullable=False,
    )
    height = sa.Column(
        sa.Integer,
        nullable=False,
    )
    source = sa.Column(
        sa.String(7),
        nullable=False,
    )
    captured_at = sa.Column(
        sa.DateTime(timezone=True),
        nullable=True,
    )
    received_at = sa.Column(
        sa.DateTime(timezone=True),
        nullable=False,
    )
    angle_key = sa.Column(
        sa.Text,
        nullable=True,
    )
    latitude = sa.Column(
        sa.Numeric,
        nullable=True,
    )
    longitude = sa.Column(
        sa.Numeric,
        nullable=True,
    )
    sealed_at = sa.Column(
        sa.DateTime(timezone=True),
        nullable=True,
    )
    superseded_at = sa.Column(
        sa.DateTime(timezone=True),
        nullable=True,
    )
    comparison_status = sa.Column(
        enum_type(enums.ComparisonStatus, name="comparison_status"),
        nullable=False,
    )
    assessment_note = sa.Column(
        sa.Text,
        nullable=True,
    )
    assessed_by_user_id = sa.Column(
        sa.Uuid(), sa.ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=True,
    )
    assessed_at = sa.Column(
        sa.DateTime(timezone=True),
        nullable=True,
    )


class InspectionFinding(UUIDMixin, Base):
    created_at = sa.Column(sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now())
    __tablename__ = "inspection_findings"
    __table_args__ = (
        sa.CheckConstraint(
            "btrim(description) <> '' AND sort_order >= 0",
            name="description",
        ),
        sa.CheckConstraint(
            "(kind = 'PREVIOUSLY_RESOLVED') = (maintenance_observation_id IS NOT NULL)",
            name="repair",
        ),
        sa.UniqueConstraint("photo_id", "sort_order"),
        sa.ForeignKeyConstraint(
            ["photo_id", "inspection_id"],
            [
                "inspection_photos.id",
                "inspection_photos.inspection_id",
            ],
            name="fk_inspection_findings_photo", ondelete="RESTRICT",
        ),
    )

    inspection_id = sa.Column(
        sa.Uuid,
        nullable=False,
    )
    photo_id = sa.Column(
        sa.Uuid,
        nullable=False,
    )
    kind = sa.Column(
        enum_type(enums.FindingKind, name="kind"),
        nullable=False,
    )
    description = sa.Column(
        sa.Text,
        nullable=False,
    )
    maintenance_observation_id = sa.Column(
        sa.Uuid(), sa.ForeignKey("item_observations.id", ondelete="RESTRICT"),
        nullable=True,
    )
    sort_order = sa.Column(
        sa.Integer,
        nullable=False,
    )
    created_by_user_id = sa.Column(
        sa.Uuid(), sa.ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
    )
