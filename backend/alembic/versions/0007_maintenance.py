"""Обслуживание имущества и отдельная история наблюдений."""

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision = "0007_maintenance"
down_revision = "0006_acts"
branch_labels = None
depends_on = None


def _enum(name: str, *values: str, length: int | None = None) -> sa.Enum:
    return sa.Enum(
        *values, native_enum=False, create_constraint=True, name=name,
        **({"length": length} if length is not None else {}),
    )


def _timestamps() -> tuple[sa.Column, ...]:
    return (
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(),
                  nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(),
                  nullable=False),
    )


def upgrade() -> None:
    op.create_table(
        "maintenance_requests",
        sa.Column("inventory_item_id", sa.Uuid(), nullable=False),
        sa.Column("move_in_revision_id", sa.Uuid(), nullable=False),
        sa.Column("created_by_user_id", sa.Uuid(), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column(
            "reported_condition", _enum(
                "reported_condition", "EXCELLENT", "GOOD", "WORN", "DAMAGED", "NOT_WORKING",
                "MISSING",
            ),
            nullable=True,
        ),
        sa.Column("is_urgent", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column(
            "status", _enum(
                "status", "DRAFT", "OPEN", "IN_PROGRESS", "RESOLVED", "CLOSED", "CANCELLED",
            ),
            nullable=False,
        ),
        sa.Column(
            "repair_option", _enum("repair_option", "SELF_REPAIR", "NOTIFY_OWNER", "RECORD_ONLY"),
            nullable=True,
        ),
        sa.Column(
            "owner_response", _enum(
                "owner_response", "CALL_TECHNICIAN", "SELF_REPAIR_COMPENSATED", "NOT_MY_CASE",
            ),
            nullable=True,
        ),
        sa.Column(
            "result_kind", _enum(
                "result_kind", "RECORDED_ONLY", "REPAIRED", "PARTIALLY_REPAIRED", "NOT_REPAIRED",
            ),
            nullable=True,
        ),
        sa.Column(
            "result_condition", _enum(
                "result_condition", "EXCELLENT", "GOOD", "WORN", "DAMAGED", "NOT_WORKING",
                "MISSING",
            ),
            nullable=True,
        ),
        sa.Column("resolution_text", sa.Text(), nullable=True),
        sa.Column("version", sa.BigInteger(), server_default=sa.text("1"), nullable=False),
        sa.Column("submitted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("closed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("cancelled_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("resolved_by_user_id", sa.Uuid(), nullable=True),
        sa.Column("closed_by_user_id", sa.Uuid(), nullable=True),
        sa.Column("id", sa.Uuid(), primary_key=True),
        *_timestamps(),
        sa.ForeignKeyConstraint(
            ["inventory_item_id"], ["inventory_items.id"], ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["move_in_revision_id"], ["act_revisions.id"], ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["created_by_user_id"], ["users.id"], ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["resolved_by_user_id"], ["users.id"], ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["closed_by_user_id"], ["users.id"], ondelete="RESTRICT",
        ),
        sa.CheckConstraint(
            "char_length(btrim(description)) BETWEEN 1 AND 2000 AND char_length(description) <= "
            "2000",
            name="description_length",
        ),
        sa.CheckConstraint(
            "version >= 1",
            name="positive_version",
        ),
        sa.CheckConstraint(
            "(status IN ('DRAFT','CANCELLED')) = (submitted_at IS NULL) AND (submitted_at IS "
            "NULL) = (repair_option IS NULL) AND (submitted_at IS NOT NULL OR owner_response IS "
            "NULL)",
            name="publication",
        ),
        sa.CheckConstraint(
            "(status = 'CANCELLED') = (cancelled_at IS NOT NULL) AND (status = 'CLOSED') = "
            "(closed_at IS NOT NULL) AND (closed_at IS NULL) = (closed_by_user_id IS NULL) AND "
            "(resolved_at IS NULL OR resolved_at >= submitted_at) AND (closed_at IS NULL OR "
            "closed_at >= coalesce(resolved_at, submitted_at))",
            name="transition_dates",
        ),
        sa.CheckConstraint(
            "(status <> 'OPEN' OR (repair_option = 'NOTIFY_OWNER' AND (owner_response IS NULL OR "
            "owner_response = 'NOT_MY_CASE'))) AND (repair_option IS DISTINCT FROM 'RECORD_ONLY' "
            "OR status = 'CLOSED') AND (status NOT IN ('IN_PROGRESS','RESOLVED','CLOSED') OR "
            "repair_option <> 'NOTIFY_OWNER' OR (owner_response IS NOT NULL AND owner_response "
            "IN ('CALL_TECHNICIAN','SELF_REPAIR_COMPENSATED')))",
            name="option_state",
        ),
        sa.CheckConstraint(
            "NOT is_urgent OR ((repair_option IS NULL OR repair_option = 'NOTIFY_OWNER') AND "
            "owner_response IS DISTINCT FROM 'SELF_REPAIR_COMPENSATED')",
            name="urgent",
        ),
        sa.CheckConstraint(
            "(status IN ('RESOLVED','CLOSED')) = (result_kind IS NOT NULL) AND (repair_option IS "
            "NOT DISTINCT FROM 'RECORD_ONLY') = (result_kind IS NOT DISTINCT FROM "
            "'RECORDED_ONLY') AND (result_kind IS NOT NULL AND result_kind <> 'RECORDED_ONLY') = "
            "(resolved_at IS NOT NULL) AND (resolved_at IS NULL) = (resolved_by_user_id IS NULL) "
            "AND (resolved_at IS NULL) = (result_condition IS NULL) AND (resolved_at IS NULL) = "
            "(resolution_text IS NULL) AND (resolution_text IS NULL OR (btrim(resolution_text) "
            "<> '' AND char_length(resolution_text) <= 2000))",
            name="result_state",
        ),
        sa.UniqueConstraint("id", "inventory_item_id"),
    )
    op.create_index(
        "ix_maintenance_requests_inventory_item_id_order",
        "maintenance_requests", ["inventory_item_id", "created_at", "id"],
    )
    op.create_index(
        "ix_maintenance_requests_created_by_user_id_order",
        "maintenance_requests", ["created_by_user_id", "status"],
    )
    op.create_index(
        "ix_maintenance_requests_status_order",
        "maintenance_requests", ["status", "created_at", "id"],
    )
    op.add_column("media_uploads", sa.Column("maintenance_request_id", sa.Uuid()))
    op.create_foreign_key(
        "fk_media_uploads_maintenance_request_id_maintenance_requests",
        "media_uploads", "maintenance_requests", ["maintenance_request_id"], ["id"],
        ondelete="RESTRICT",
    )
    op.create_index(
        "ix_media_uploads_maintenance_request_id", "media_uploads", ["maintenance_request_id"],
    )
    op.create_unique_constraint(
        "uq_media_uploads_maintenance", "media_uploads",
        ["media_id", "storage_key", "context", "maintenance_request_id"],
    )
    op.drop_constraint(op.f("ck_media_uploads_context_target"), "media_uploads", type_="check")
    op.create_check_constraint(
        op.f("ck_media_uploads_context_target"), "media_uploads",
        "(maintenance_request_id IS NULL AND ((context = 'ORIGINAL' AND review_id IS NULL "
        "AND reserved_item_id IS NULL) OR (context = 'REVIEW_DISPUTE' AND target_kind = "
        "'ITEM' AND review_id IS NOT NULL AND reserved_item_id IS NULL) OR (context = "
        "'REVIEW_ADDITION' AND target_kind = 'ROOM' AND review_id IS NOT NULL AND "
        "reserved_item_id IS NOT NULL))) OR (context IN ('MAINT_BEFORE','MAINT_AFTER') AND "
        "target_kind = 'ITEM' AND maintenance_request_id IS NOT NULL AND review_id IS NULL "
        "AND reserved_item_id IS NULL)",
    )
    op.create_table(
        "maintenance_events",
        sa.Column("request_id", sa.Uuid(), nullable=False),
        sa.Column("actor_id", sa.Uuid(), nullable=False),
        sa.Column("request_version", sa.BigInteger(), nullable=False),
        sa.Column(
            "event_type", _enum(
                "event_type", "CREATED", "DRAFT_UPDATED", "PHOTO_ADDED", "PHOTO_REMOVED",
                "SUBMITTED", "OPTION_CHANGED", "OWNER_RESPONDED", "COMMENT_ADDED",
                "RESOLUTION_RECORDED", "CLOSED", "DRAFT_CANCELLED",
            ),
            nullable=False,
        ),
        sa.Column(
            "from_status", _enum(
                "from_status", "DRAFT", "OPEN", "IN_PROGRESS", "RESOLVED", "CLOSED", "CANCELLED",
            ),
            nullable=True,
        ),
        sa.Column(
            "to_status", _enum(
                "to_status", "DRAFT", "OPEN", "IN_PROGRESS", "RESOLVED", "CLOSED", "CANCELLED",
            ),
            nullable=False,
        ),
        sa.Column("comment", sa.Text(), nullable=True),
        sa.Column("payload", postgresql.JSONB(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.ForeignKeyConstraint(
            ["request_id"], ["maintenance_requests.id"], ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["actor_id"], ["users.id"], ondelete="RESTRICT",
        ),
        sa.CheckConstraint(
            "request_version >= 1 AND (request_version = 1) = (event_type = 'CREATED') AND "
            "(from_status IS NULL) = (event_type = 'CREATED')",
            name="positive_version",
        ),
        sa.CheckConstraint(
            "comment IS NULL OR (btrim(comment) <> '' AND char_length(comment) <= 2000)",
            name="comment_length",
        ),
        sa.CheckConstraint(
            "jsonb_typeof(payload) = 'object'",
            name="payload_object",
        ),
        sa.UniqueConstraint("request_id", "request_version"),
        sa.UniqueConstraint("id", "request_id", "actor_id"),
    )
    op.create_index(
        "ix_maintenance_events_request_id_order",
        "maintenance_events", ["request_id", "created_at", "id"],
    )
    op.create_index(
        "ix_maintenance_events_created_at_order",
        "maintenance_events", ["created_at", "id"],
    )
    op.create_table(
        "maintenance_photos",
        sa.Column("request_id", sa.Uuid(), nullable=False),
        sa.Column("uploaded_by_user_id", sa.Uuid(), nullable=False),
        sa.Column("phase", _enum("phase", "BEFORE", "AFTER"), nullable=False),
        sa.Column("context", sa.String(15), nullable=False),
        sa.Column("storage_key", sa.Text(), nullable=False),
        sa.Column("content_type", sa.Text(), nullable=False),
        sa.Column("size_bytes", sa.BigInteger(), nullable=False),
        sa.Column("sha256", sa.String(64), nullable=False),
        sa.Column("width", sa.Integer(), nullable=False),
        sa.Column("height", sa.Integer(), nullable=False),
        sa.Column("source", _enum("source", "CAMERA", "GALLERY"), nullable=False),
        sa.Column("captured_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("received_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("angle_key", sa.Text(), nullable=True),
        sa.Column("id", sa.Uuid(), primary_key=True),
        *_timestamps(),
        sa.ForeignKeyConstraint(
            ["request_id"], ["maintenance_requests.id"], ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["uploaded_by_user_id"], ["users.id"], ondelete="RESTRICT",
        ),
        sa.CheckConstraint(
            "(phase = 'BEFORE' AND context = 'MAINT_BEFORE') OR (phase = 'AFTER' AND context = "
            "'MAINT_AFTER')",
            name="photo_phase",
        ),
        sa.CheckConstraint(
            "width > 0 AND height > 0 AND size_bytes > 0",
            name="dimensions",
        ),
        sa.CheckConstraint(
            "sha256 ~ '^[0-9a-f]{64}$'",
            name="sha256_format",
        ),
        sa.CheckConstraint(
            "content_type IN ('image/jpeg','image/png','image/webp')",
            name="content_type",
        ),
        sa.CheckConstraint(
            "char_length(angle_key) <= 64",
            name="angle_length",
        ),
        sa.UniqueConstraint("storage_key"),
        sa.ForeignKeyConstraint(
            ["id", "storage_key", "context", "request_id"],
            [
                "media_uploads.media_id",
                "media_uploads.storage_key",
                "media_uploads.context",
                "media_uploads.maintenance_request_id",
            ],
            name="fk_maintenance_photos_upload", ondelete="RESTRICT",
        ),
    )
    op.create_index(
        "ix_maintenance_photos_request_id_order",
        "maintenance_photos", ["request_id", "received_at", "id"],
    )
    op.create_table(
        "item_observations",
        sa.Column("inventory_item_id", sa.Uuid(), nullable=False),
        sa.Column("maintenance_request_id", sa.Uuid(), nullable=False),
        sa.Column("event_id", sa.Uuid(), nullable=False),
        sa.Column("reported_by_user_id", sa.Uuid(), nullable=False),
        sa.Column("kind", _enum("kind", "ISSUE_REPORTED", "REPAIR_RESULT"), nullable=False),
        sa.Column(
            "condition", _enum(
                "condition", "EXCELLENT", "GOOD", "WORN", "DAMAGED", "NOT_WORKING", "MISSING",
            ),
            nullable=True,
        ),
        sa.Column("note", sa.Text(), nullable=False),
        sa.Column("observed_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.ForeignKeyConstraint(
            ["inventory_item_id"], ["inventory_items.id"], ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["reported_by_user_id"], ["users.id"], ondelete="RESTRICT",
        ),
        sa.CheckConstraint(
            "kind <> 'REPAIR_RESULT' OR condition IS NOT NULL",
            name="repair_condition",
        ),
        sa.CheckConstraint(
            "btrim(note) <> '' AND char_length(note) <= 2000",
            name="note_length",
        ),
        sa.UniqueConstraint("event_id"),
        sa.UniqueConstraint("maintenance_request_id", "kind"),
        sa.ForeignKeyConstraint(
            ["maintenance_request_id", "inventory_item_id"],
            [
                "maintenance_requests.id",
                "maintenance_requests.inventory_item_id",
            ],
            name="fk_observation_request_item", ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["event_id", "maintenance_request_id", "reported_by_user_id"],
            [
                "maintenance_events.id",
                "maintenance_events.request_id",
                "maintenance_events.actor_id",
            ],
            name="fk_observation_event_actor", ondelete="RESTRICT",
        ),
    )
    op.create_index(
        "ix_item_observations_inventory_item_id_order",
        "item_observations", ["inventory_item_id", "observed_at", "id"],
    )


def downgrade() -> None:
    op.execute("""
        DO $$ BEGIN
            LOCK TABLE maintenance_requests, maintenance_events, maintenance_photos,
                item_observations, media_uploads IN ACCESS EXCLUSIVE MODE;
            IF EXISTS (SELECT FROM maintenance_requests)
                OR EXISTS (SELECT FROM item_observations)
                OR EXISTS (SELECT FROM media_uploads WHERE maintenance_request_id IS NOT NULL)
            THEN
                RAISE EXCEPTION 'Нельзя удалить историю обслуживания и журнал загрузок';
            END IF;
        END $$;
    """)
    op.drop_table("item_observations")
    op.drop_table("maintenance_photos")
    op.drop_table("maintenance_events")
    op.drop_constraint(op.f("ck_media_uploads_context_target"), "media_uploads", type_="check")
    op.create_check_constraint(
        op.f("ck_media_uploads_context_target"), "media_uploads",
        "(context = 'ORIGINAL' AND review_id IS NULL AND reserved_item_id IS NULL) OR "
        "(context = 'REVIEW_DISPUTE' AND target_kind = 'ITEM' AND review_id IS NOT NULL AND "
        "reserved_item_id IS NULL) OR (context = 'REVIEW_ADDITION' AND target_kind = 'ROOM' "
        "AND review_id IS NOT NULL AND reserved_item_id IS NOT NULL)",
    )
    op.drop_constraint("uq_media_uploads_maintenance", "media_uploads", type_="unique")
    op.drop_index("ix_media_uploads_maintenance_request_id", table_name="media_uploads")
    op.drop_constraint(
        "fk_media_uploads_maintenance_request_id_maintenance_requests", "media_uploads",
        type_="foreignkey",
    )
    op.drop_column("media_uploads", "maintenance_request_id")
    op.drop_table("maintenance_requests")
