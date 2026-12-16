"""Промежуточные осмотры, кадры и наблюдения."""

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB

from alembic import op

revision = "0008_inspections"
down_revision = "0007_maintenance"


def _kind(length, extended):
    name = op.f("ck_item_observations_kind")
    op.drop_constraint(name, "item_observations", type_="check")
    op.alter_column("item_observations", "kind", type_=sa.String(length))
    extra = ", 'INSPECTION_RESULT'" if extended else ""
    op.create_check_constraint(
        name, "item_observations", f"kind IN ('ISSUE_REPORTED', 'REPAIR_RESULT'{extra})",
    )


def upgrade() -> None:
    op.create_table(
        "inspections",
        sa.Column(
            "contract_id",
            sa.Uuid(), sa.ForeignKey("contracts.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column(
            "inventory_id",
            sa.Uuid(), sa.ForeignKey("inventories.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column(
            "move_in_revision_id",
            sa.Uuid(), sa.ForeignKey("act_revisions.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column(
            "move_in_sha256",
            sa.String(64),
            nullable=False,
        ),
        sa.Column(
            "requested_by_user_id",
            sa.Uuid(), sa.ForeignKey("users.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column(
            "assigned_to_user_id",
            sa.Uuid(), sa.ForeignKey("users.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column(
            "status",
            sa.Enum(
                "REQUESTED",
                "IN_PROGRESS",
                "SUBMITTED",
                "COMPLETED",
                "CANCELLED",
                name="status", native_enum=False, create_constraint=True,
            ),
            nullable=False,
        ),
        sa.Column(
            "version",
            sa.BigInteger,
            nullable=False,
        ),
        sa.Column(
            "comment",
            sa.Text,
            nullable=True,
        ),
        sa.Column(
            "due_on",
            sa.Date,
            nullable=False,
        ),
        sa.Column(
            "deadline_timezone",
            sa.Text,
            nullable=False,
        ),
        sa.Column(
            "requested_at",
            sa.DateTime(timezone=True),
            nullable=False,
        ),
        sa.Column(
            "started_at",
            sa.DateTime(timezone=True),
            nullable=True,
        ),
        sa.Column(
            "submission_number",
            sa.Integer,
            nullable=False,
        ),
        sa.Column(
            "submitted_at",
            sa.DateTime(timezone=True),
            nullable=True,
        ),
        sa.Column(
            "completed_by_user_id",
            sa.Uuid(), sa.ForeignKey("users.id", ondelete="RESTRICT"),
            nullable=True,
        ),
        sa.Column(
            "completed_at",
            sa.DateTime(timezone=True),
            nullable=True,
        ),
        sa.Column(
            "cancelled_by_user_id",
            sa.Uuid(), sa.ForeignKey("users.id", ondelete="RESTRICT"),
            nullable=True,
        ),
        sa.Column(
            "cancelled_at",
            sa.DateTime(timezone=True),
            nullable=True,
        ),
        sa.Column(
            "cancel_reason",
            sa.Text,
            nullable=True,
        ),
        sa.Column(
            "report_snapshot",
            JSONB(none_as_null=True),
            nullable=True,
        ),
        sa.Column(
            "report_sha256",
            sa.String(64),
            nullable=True,
        ),
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("created_at", sa.DateTime(timezone=True),
                  nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True),
                  nullable=False, server_default=sa.func.now()),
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
    op.create_index(
        "uq_inspections_open", "inspections",
        ["contract_id"],
        unique=True, postgresql_where=sa.text("status IN ('REQUESTED','IN_PROGRESS','SUBMITTED')"),
    )
    op.create_index(
        "ix_inspections_contract", "inspections",
        ["contract_id", "requested_at", "id"],
    )
    op.create_index(
        "ix_inspections_assigned", "inspections",
        ["assigned_to_user_id"],
    )
    op.create_table(
        "inspection_rooms",
        sa.Column(
            "inspection_id",
            sa.Uuid(), sa.ForeignKey("inspections.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column(
            "inventory_room_id",
            sa.Uuid(), sa.ForeignKey("inventory_rooms.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column(
            "room_snapshot",
            JSONB(none_as_null=True),
            nullable=False,
        ),
        sa.Column(
            "sort_order",
            sa.Integer,
            nullable=False,
        ),
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("created_at", sa.DateTime(timezone=True),
                  nullable=False, server_default=sa.func.now()),
        sa.CheckConstraint(
            "sort_order >= 0",
            name="position",
        ),
        sa.UniqueConstraint("inspection_id", "inventory_room_id"),
        sa.UniqueConstraint("id", "inspection_id"),
    )
    op.create_table(
        "inspection_tasks",
        sa.Column(
            "inspection_id",
            sa.Uuid(), sa.ForeignKey("inspections.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column(
            "inspection_room_id",
            sa.Uuid,
            nullable=False,
        ),
        sa.Column(
            "inventory_item_id",
            sa.Uuid(), sa.ForeignKey("inventory_items.id", ondelete="RESTRICT"),
            nullable=True,
        ),
        sa.Column(
            "kind",
            sa.Enum(
                "REFERENCE",
                "NO_BASELINE",
                name="kind", native_enum=False, create_constraint=True,
            ),
            nullable=False,
        ),
        sa.Column(
            "original_media_id",
            sa.Uuid(), sa.ForeignKey("media_files.id", ondelete="RESTRICT"),
            nullable=True,
        ),
        sa.Column(
            "review_evidence_id",
            sa.Uuid(), sa.ForeignKey("review_evidence_files.id", ondelete="RESTRICT"),
            nullable=True,
        ),
        sa.Column(
            "baseline_sha256",
            sa.String(64),
            nullable=True,
        ),
        sa.Column(
            "baseline_photo_snapshot",
            JSONB(none_as_null=True),
            nullable=True,
        ),
        sa.Column(
            "target_snapshot",
            JSONB(none_as_null=True),
            nullable=False,
        ),
        sa.Column(
            "angle_key",
            sa.Text,
            nullable=True,
        ),
        sa.Column(
            "sort_order",
            sa.Integer,
            nullable=False,
        ),
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("created_at", sa.DateTime(timezone=True),
                  nullable=False, server_default=sa.func.now()),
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
    op.create_index(
        "uq_inspection_tasks_original", "inspection_tasks",
        ["inspection_id", "original_media_id"],
        unique=True, postgresql_where=sa.text("original_media_id IS NOT NULL"),
    )
    op.create_index(
        "uq_inspection_tasks_evidence", "inspection_tasks",
        ["inspection_id", "review_evidence_id"],
        unique=True, postgresql_where=sa.text("review_evidence_id IS NOT NULL"),
    )
    op.create_index(
        "uq_inspection_tasks_missing", "inspection_tasks",
        ["inspection_id", "inventory_item_id"],
        unique=True, postgresql_where=sa.text("kind = 'NO_BASELINE'"),
    )
    op.create_table(
        "inspection_events",
        sa.Column(
            "inspection_id",
            sa.Uuid(), sa.ForeignKey("inspections.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column(
            "actor_id",
            sa.Uuid(), sa.ForeignKey("users.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column(
            "event_type",
            sa.Enum(
                "REQUESTED",
                "STARTED",
                "SUBMITTED",
                "RETAKE_REQUESTED",
                "COMPLETED",
                "CANCELLED",
                name="event_type", native_enum=False, create_constraint=True,
            ),
            nullable=False,
        ),
        sa.Column(
            "inspection_version",
            sa.BigInteger,
            nullable=False,
        ),
        sa.Column(
            "payload",
            JSONB(none_as_null=True),
            nullable=False,
        ),
        sa.Column(
            "occurred_at",
            sa.DateTime(timezone=True),
            nullable=False,
        ),
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("created_at", sa.DateTime(timezone=True),
                  nullable=False, server_default=sa.func.now()),
        sa.CheckConstraint(
            "inspection_version > 0",
            name="version",
        ),
        sa.UniqueConstraint("inspection_id", "inspection_version"),
        sa.UniqueConstraint("id", "inspection_id", "actor_id"),
    )
    op.add_column("media_uploads", sa.Column("inspection_id", sa.Uuid()))
    op.add_column("media_uploads", sa.Column("inspection_task_id", sa.Uuid()))
    op.create_foreign_key(
        "fk_media_inspection_task", "media_uploads", "inspection_tasks",
        ["inspection_task_id", "inspection_id"], ["id", "inspection_id"], ondelete="RESTRICT",
    )
    op.create_unique_constraint(
        "uq_media_inspection", "media_uploads",
        ["media_id", "storage_key", "context", "inspection_id", "inspection_task_id"],
    )
    op.create_index("ix_media_inspection", "media_uploads", ["context", "state", "inspection_id"])
    op.drop_constraint(op.f("ck_media_uploads_context_target"), "media_uploads", type_="check")
    op.create_check_constraint(
        op.f("ck_media_uploads_context_target"), "media_uploads",
        "(inspection_id IS NULL AND inspection_task_id IS NULL AND "
        "((maintenance_request_id IS NULL AND ((context = 'ORIGINAL' AND review_id IS "
        "NULL AND reserved_item_id IS NULL) OR (context = 'REVIEW_DISPUTE' AND "
        "target_kind = 'ITEM' AND review_id IS NOT NULL AND reserved_item_id IS NULL) OR "
        "(context = 'REVIEW_ADDITION' AND target_kind = 'ROOM' AND review_id IS NOT NULL "
        "AND reserved_item_id IS NOT NULL))) OR (context IN "
        "('MAINT_BEFORE','MAINT_AFTER') AND target_kind = 'ITEM' AND "
        "maintenance_request_id IS NOT NULL AND review_id IS NULL AND reserved_item_id "
        "IS NULL))) OR (context = 'INSPECTION' AND inspection_id IS NOT NULL AND "
        "inspection_task_id IS NOT NULL AND review_id IS NULL AND reserved_item_id IS "
        "NULL AND maintenance_request_id IS NULL)",
    )
    op.add_column("item_observations", sa.Column("inspection_id", sa.Uuid()))
    op.add_column("item_observations", sa.Column("inspection_event_id", sa.Uuid()))
    op.alter_column("item_observations", "maintenance_request_id", nullable=True)
    op.alter_column("item_observations", "event_id", nullable=True)
    _kind(17, True)
    op.create_check_constraint(
        op.f("ck_item_observations_observation_source"), "item_observations",
        "(kind IN ('ISSUE_REPORTED','REPAIR_RESULT') AND maintenance_request_id IS NOT "
        "NULL AND event_id IS NOT NULL AND inspection_id IS NULL AND inspection_event_id "
        "IS NULL) OR (kind = 'INSPECTION_RESULT' AND inspection_id IS NOT NULL AND "
        "inspection_event_id IS NOT NULL AND maintenance_request_id IS NULL AND event_id "
        "IS NULL AND condition IS NOT NULL)",
    )
    op.create_unique_constraint(
        "uq_observation_inspection", "item_observations",
        ["inspection_id", "inventory_item_id", "kind"],
    )
    op.create_foreign_key(
        "fk_observation_inspection_event", "item_observations", "inspection_events",
        ["inspection_event_id", "inspection_id", "reported_by_user_id"],
        ["id", "inspection_id", "actor_id"], ondelete="RESTRICT",
    )
    op.create_table(
        "inspection_photos",
        sa.Column(
            "inspection_id",
            sa.Uuid,
            nullable=False,
        ),
        sa.Column(
            "task_id",
            sa.Uuid,
            nullable=False,
        ),
        sa.Column(
            "upload_context",
            sa.String(15),
            nullable=False,
        ),
        sa.Column(
            "uploaded_by_user_id",
            sa.Uuid(), sa.ForeignKey("users.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column(
            "storage_key",
            sa.Text,
            nullable=False,
        ),
        sa.Column(
            "content_type",
            sa.Text,
            nullable=False,
        ),
        sa.Column(
            "size_bytes",
            sa.BigInteger,
            nullable=False,
        ),
        sa.Column(
            "sha256",
            sa.String(64),
            nullable=False,
        ),
        sa.Column(
            "width",
            sa.Integer,
            nullable=False,
        ),
        sa.Column(
            "height",
            sa.Integer,
            nullable=False,
        ),
        sa.Column(
            "source",
            sa.String(7),
            nullable=False,
        ),
        sa.Column(
            "captured_at",
            sa.DateTime(timezone=True),
            nullable=True,
        ),
        sa.Column(
            "received_at",
            sa.DateTime(timezone=True),
            nullable=False,
        ),
        sa.Column(
            "angle_key",
            sa.Text,
            nullable=True,
        ),
        sa.Column(
            "latitude",
            sa.Numeric,
            nullable=True,
        ),
        sa.Column(
            "longitude",
            sa.Numeric,
            nullable=True,
        ),
        sa.Column(
            "sealed_at",
            sa.DateTime(timezone=True),
            nullable=True,
        ),
        sa.Column(
            "superseded_at",
            sa.DateTime(timezone=True),
            nullable=True,
        ),
        sa.Column(
            "comparison_status",
            sa.Enum(
                "PENDING",
                "NO_CHANGE",
                "CHANGES_FOUND",
                "NOT_COMPARABLE",
                "CURRENT_ONLY",
                name="comparison_status", native_enum=False, create_constraint=True,
            ),
            nullable=False,
        ),
        sa.Column(
            "assessment_note",
            sa.Text,
            nullable=True,
        ),
        sa.Column(
            "assessed_by_user_id",
            sa.Uuid(), sa.ForeignKey("users.id", ondelete="RESTRICT"),
            nullable=True,
        ),
        sa.Column(
            "assessed_at",
            sa.DateTime(timezone=True),
            nullable=True,
        ),
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("created_at", sa.DateTime(timezone=True),
                  nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True),
                  nullable=False, server_default=sa.func.now()),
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
    op.create_index(
        "uq_inspection_photos_current", "inspection_photos",
        ["task_id"],
        unique=True, postgresql_where=sa.text("superseded_at IS NULL"),
    )
    op.create_index(
        "ix_inspection_photos_inspection", "inspection_photos",
        ["inspection_id"],
    )
    op.create_table(
        "inspection_findings",
        sa.Column(
            "inspection_id",
            sa.Uuid,
            nullable=False,
        ),
        sa.Column(
            "photo_id",
            sa.Uuid,
            nullable=False,
        ),
        sa.Column(
            "kind",
            sa.Enum(
                "WEAR",
                "DAMAGE",
                "PREVIOUSLY_RESOLVED",
                "UNCLASSIFIED",
                name="kind", native_enum=False, create_constraint=True,
            ),
            nullable=False,
        ),
        sa.Column(
            "description",
            sa.Text,
            nullable=False,
        ),
        sa.Column(
            "maintenance_observation_id",
            sa.Uuid(), sa.ForeignKey("item_observations.id", ondelete="RESTRICT"),
            nullable=True,
        ),
        sa.Column(
            "sort_order",
            sa.Integer,
            nullable=False,
        ),
        sa.Column(
            "created_by_user_id",
            sa.Uuid(), sa.ForeignKey("users.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("created_at", sa.DateTime(timezone=True),
                  nullable=False, server_default=sa.func.now()),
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


def downgrade() -> None:
    op.execute("""
        DO $$ BEGIN
            LOCK TABLE inspections, item_observations, media_uploads IN ACCESS EXCLUSIVE MODE;
            IF EXISTS (SELECT FROM inspections)
               OR EXISTS (SELECT FROM media_uploads WHERE inspection_id IS NOT NULL)
               OR EXISTS (SELECT FROM item_observations WHERE inspection_id IS NOT NULL)
            THEN
                RAISE EXCEPTION 'Нельзя удалить историю осмотров';
            END IF;
        END $$;
    """)
    op.drop_table("inspection_findings")
    op.drop_table("inspection_photos")
    op.drop_constraint("fk_observation_inspection_event", "item_observations", type_="foreignkey")
    op.drop_constraint("uq_observation_inspection", "item_observations", type_="unique")
    op.drop_constraint(
        op.f("ck_item_observations_observation_source"), "item_observations", type_="check",
    )
    _kind(14, False)
    op.alter_column("item_observations", "maintenance_request_id", nullable=False)
    op.alter_column("item_observations", "event_id", nullable=False)
    op.drop_column("item_observations", "inspection_event_id")
    op.drop_column("item_observations", "inspection_id")
    op.drop_constraint(op.f("ck_media_uploads_context_target"), "media_uploads", type_="check")
    op.create_check_constraint(
        op.f("ck_media_uploads_context_target"), "media_uploads",
        "(maintenance_request_id IS NULL AND ((context = 'ORIGINAL' AND review_id IS "
        "NULL AND reserved_item_id IS NULL) OR (context = 'REVIEW_DISPUTE' AND "
        "target_kind = 'ITEM' AND review_id IS NOT NULL AND reserved_item_id IS NULL) OR "
        "(context = 'REVIEW_ADDITION' AND target_kind = 'ROOM' AND review_id IS NOT NULL "
        "AND reserved_item_id IS NOT NULL))) OR (context IN "
        "('MAINT_BEFORE','MAINT_AFTER') AND target_kind = 'ITEM' AND "
        "maintenance_request_id IS NOT NULL AND review_id IS NULL AND reserved_item_id "
        "IS NULL)",
    )
    op.drop_constraint("fk_media_inspection_task", "media_uploads", type_="foreignkey")
    op.drop_constraint("uq_media_inspection", "media_uploads", type_="unique")
    op.drop_index("ix_media_inspection", table_name="media_uploads")
    op.drop_column("media_uploads", "inspection_task_id")
    op.drop_column("media_uploads", "inspection_id")
    op.drop_table("inspection_events")
    op.drop_table("inspection_tasks")
    op.drop_table("inspection_rooms")
    op.drop_table("inspections")
