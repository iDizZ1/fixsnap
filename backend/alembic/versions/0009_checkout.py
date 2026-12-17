"""Итоговый осмотр, расчёт депозита и редакции акта выезда."""

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB

from alembic import op

revision = "0009_checkout"
down_revision = "0008_inspections"


def upgrade():
    op.drop_constraint(op.f("ck_media_uploads_context_target"), "media_uploads", type_="check")
    op.drop_constraint(op.f("ck_item_observations_observation_source"), "item_observations")
    op.drop_constraint(op.f("ck_act_revisions_revision_state"), "act_revisions", type_="check")
    op.drop_constraint(op.f("ck_acts_kind"), "acts", type_="check")
    op.drop_constraint(op.f("ck_item_observations_kind"), "item_observations", type_="check")
    op.alter_column("acts", "kind", type_=sa.String(8))
    op.create_unique_constraint("uq_act_source", "acts", ["id", "kind"])
    op.add_column("act_revisions", sa.Column(
        "kind", sa.String(8), nullable=False, server_default="MOVE_IN",
    ))
    op.create_foreign_key(
        "fk_act_source", "act_revisions", "acts", ["act_id", "kind"], ["id", "kind"],
        ondelete="RESTRICT",
    )
    op.alter_column("act_revisions", "review_id", nullable=True)
    op.add_column("media_uploads", sa.Column("checkout_id", sa.Uuid()))
    op.add_column("media_uploads", sa.Column("checkout_task_id", sa.Uuid()))
    op.add_column("media_uploads", sa.Column("checkout_finding_id", sa.Uuid()))
    op.add_column("media_uploads", sa.Column("capture_generation", sa.Integer()))
    op.add_column("item_observations", sa.Column("move_out_revision_id", sa.Uuid()))
    op.add_column("act_revisions", sa.Column("checkout_id", sa.Uuid()))
    op.add_column("act_revisions", sa.Column("checkout_version", sa.BigInteger()))
    op.add_column("act_revisions", sa.Column("finalized_checkout_version", sa.BigInteger()))
    op.create_check_constraint(
        op.f("ck_media_uploads_context_target"), "media_uploads",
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
    )
    op.create_check_constraint(
        op.f("ck_item_observations_observation_source"), "item_observations",
        "(move_out_revision_id IS NULL AND ((kind IN ('ISSUE_REPORTED','REPAIR_RESULT') "
        "AND maintenance_request_id IS NOT NULL AND event_id IS NOT NULL AND "
        "inspection_id IS NULL AND inspection_event_id IS NULL) OR (kind = "
        "'INSPECTION_RESULT' AND inspection_id IS NOT NULL AND inspection_event_id IS NOT "
        "NULL AND maintenance_request_id IS NULL AND event_id IS NULL AND condition IS "
        "NOT NULL))) OR (kind = 'MOVE_OUT' AND move_out_revision_id IS NOT NULL AND "
        "maintenance_request_id IS NULL AND event_id IS NULL AND inspection_id IS NULL "
        "AND inspection_event_id IS NULL)",
    )
    op.create_check_constraint(
        op.f("ck_act_revisions_revision_state"), "act_revisions",
        "(state = 'SIGNED' AND signed_at IS NOT NULL AND finalized_inventory_revision IS "
        "NOT NULL AND finalized_inventory_revision >= inventory_revision AND "
        "superseded_at IS NULL) OR (state = 'SUPERSEDED' AND superseded_at IS NOT NULL "
        "AND signed_at IS NULL AND finalized_inventory_revision IS NULL) OR (state = "
        "'PREPARED' AND signed_at IS NULL AND superseded_at IS NULL AND "
        "finalized_inventory_revision IS NULL)",
    )
    op.create_check_constraint(
        op.f("ck_act_revisions_source"), "act_revisions",
        "(kind = 'MOVE_IN' AND review_id IS NOT NULL AND checkout_id IS NULL AND "
        "checkout_version IS NULL AND finalized_checkout_version IS NULL AND (state <> "
        "'SIGNED' OR finalized_inventory_revision > inventory_revision)) OR (kind = "
        "'MOVE_OUT' AND review_id IS NULL AND checkout_id IS NOT NULL AND "
        "checkout_version IS NOT NULL AND checkout_version > 0 AND ((state = 'SIGNED' AND "
        "finalized_checkout_version IS NOT NULL AND finalized_checkout_version = "
        "checkout_version + 1 AND finalized_inventory_revision = inventory_revision) OR "
        "(state <> 'SIGNED' AND finalized_checkout_version IS NULL)))",
    )
    op.create_check_constraint(
        op.f("ck_acts_kind"), "acts",
        "kind IN ('MOVE_IN','MOVE_OUT')",
    )
    op.create_check_constraint(
        op.f("ck_item_observations_kind"), "item_observations",
        "kind IN ('INSPECTION_RESULT','ISSUE_REPORTED','REPAIR_RESULT','MOVE_OUT')",
    )
    op.create_unique_constraint(
        "uq_checkout_upload", "media_uploads",
        ["media_id", "storage_key", "context", "checkout_id", "checkout_task_id",
         "capture_generation"],
    )
    op.create_index("ix_media_checkout", "media_uploads", ["checkout_id", "state"])
    op.create_table(
        "checkouts",
        sa.Column(
            "id", sa.Uuid(), primary_key=True,
        ),
        sa.Column(
            "contract_id", sa.Uuid(),
            sa.ForeignKey("contracts.id", ondelete="RESTRICT"), nullable=False,
        ),
        sa.Column(
            "move_in_revision_id", sa.Uuid(),
            sa.ForeignKey("act_revisions.id", ondelete="RESTRICT"), nullable=False,
        ),
        sa.Column(
            "status", sa.Text(), nullable=False,
        ),
        sa.Column(
            "version", sa.BigInteger(), nullable=False,
        ),
        sa.Column(
            "original_ends_on", sa.Date(), nullable=False,
        ),
        sa.Column(
            "planned_checkout_on", sa.Date(), nullable=False,
        ),
        sa.Column(
            "timezone", sa.Text(), nullable=False,
        ),
        sa.Column(
            "started_at", sa.DateTime(timezone=True), nullable=True,
        ),
        sa.Column(
            "started_by_user_id", sa.Uuid(),
            sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=True,
        ),
        sa.Column(
            "submission_number", sa.Integer(), nullable=False,
        ),
        sa.Column(
            "last_submitted_at", sa.DateTime(timezone=True), nullable=True,
        ),
        sa.Column(
            "completed_at", sa.DateTime(timezone=True), nullable=True,
        ),
        sa.UniqueConstraint("contract_id"),
        sa.CheckConstraint(
            "version > 0 AND submission_number >= 0 AND status IN "
            "('SCHEDULED','CAPTURING','IN_REVIEW','COMPLETED') AND (status = 'SCHEDULED') = "
            "(started_at IS NULL) AND (started_at IS NULL) = (started_by_user_id IS NULL) AND "
            "(status = 'COMPLETED') = (completed_at IS NOT NULL) AND (submission_number = 0) "
            "= (last_submitted_at IS NULL) AND (status NOT IN ('IN_REVIEW','COMPLETED') OR "
            "submission_number > 0)",
            name="state",
        ),
    )
    op.create_table(
        "checkout_tasks",
        sa.Column(
            "id", sa.Uuid(), primary_key=True,
        ),
        sa.Column(
            "checkout_id", sa.Uuid(),
            sa.ForeignKey("checkouts.id", ondelete="RESTRICT"), nullable=False,
        ),
        sa.Column(
            "room_id", sa.Uuid(),
            sa.ForeignKey("inventory_rooms.id", ondelete="RESTRICT"), nullable=False,
        ),
        sa.Column(
            "item_id", sa.Uuid(),
            sa.ForeignKey("inventory_items.id", ondelete="RESTRICT"), nullable=True,
        ),
        sa.Column(
            "sort_order", sa.Integer(), nullable=False,
        ),
        sa.Column(
            "kind", sa.Text(), nullable=False,
        ),
        sa.Column(
            "reference_photo", JSONB(none_as_null=True), nullable=True,
        ),
        sa.Column(
            "target_snapshot", JSONB(none_as_null=True), nullable=False,
        ),
        sa.Column(
            "capture_generation", sa.Integer(), nullable=False,
        ),
        sa.Column(
            "owner_review", JSONB(none_as_null=True), nullable=True,
        ),
        sa.Column(
            "tenant_review", JSONB(none_as_null=True), nullable=True,
        ),
        sa.UniqueConstraint("id", "checkout_id"),
        sa.UniqueConstraint("checkout_id", "sort_order"),
        sa.CheckConstraint(
            "capture_generation > 0 AND sort_order >= 0 AND ((kind = 'REFERENCE' AND "
            "reference_photo IS NOT NULL) OR (kind = 'NO_BASELINE' AND item_id IS NOT NULL "
            "AND reference_photo IS NULL))",
            name="target",
        ),
    )
    op.create_table(
        "checkout_events",
        sa.Column(
            "id", sa.Uuid(), primary_key=True,
        ),
        sa.Column(
            "checkout_id", sa.Uuid(),
            sa.ForeignKey("checkouts.id", ondelete="RESTRICT"), nullable=False,
        ),
        sa.Column(
            "checkout_version", sa.BigInteger(), nullable=False,
        ),
        sa.Column(
            "actor_id", sa.Uuid(),
            sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False,
        ),
        sa.Column(
            "event_type", sa.Text(), nullable=False,
        ),
        sa.Column(
            "payload", JSONB(none_as_null=True), nullable=False,
        ),
        sa.Column(
            "occurred_at", sa.DateTime(timezone=True), nullable=False,
        ),
        sa.UniqueConstraint("checkout_id", "checkout_version"),
        sa.CheckConstraint(
            "checkout_version > 0",
            name="version",
        ),
    )
    op.create_table(
        "checkout_photos",
        sa.Column(
            "id", sa.Uuid(), primary_key=True,
        ),
        sa.Column(
            "checkout_id", sa.Uuid(), nullable=False,
        ),
        sa.Column(
            "task_id", sa.Uuid(), nullable=False,
        ),
        sa.Column(
            "capture_generation", sa.Integer(), nullable=False,
        ),
        sa.Column(
            "finding_id", sa.Uuid(), nullable=True,
        ),
        sa.Column(
            "upload_context", sa.Text(), nullable=False,
        ),
        sa.Column(
            "capture_kind", sa.Text(), nullable=True,
        ),
        sa.Column(
            "capture_note", sa.Text(), nullable=True,
        ),
        sa.Column(
            "storage_key", sa.Text(), nullable=False,
        ),
        sa.Column(
            "uploaded_by_user_id", sa.Uuid(),
            sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False,
        ),
        sa.Column(
            "content_type", sa.Text(), nullable=False,
        ),
        sa.Column(
            "size_bytes", sa.BigInteger(), nullable=False,
        ),
        sa.Column(
            "sha256", sa.Text(), nullable=False,
        ),
        sa.Column(
            "width", sa.Integer(), nullable=False,
        ),
        sa.Column(
            "height", sa.Integer(), nullable=False,
        ),
        sa.Column(
            "source", sa.Text(), nullable=False,
        ),
        sa.Column(
            "captured_at", sa.DateTime(timezone=True), nullable=True,
        ),
        sa.Column(
            "received_at", sa.DateTime(timezone=True), nullable=False,
        ),
        sa.Column(
            "angle_key", sa.Text(), nullable=True,
        ),
        sa.Column(
            "sealed_at", sa.DateTime(timezone=True), nullable=True,
        ),
        sa.Column(
            "superseded_at", sa.DateTime(timezone=True), nullable=True,
        ),
        sa.UniqueConstraint("storage_key"),
        sa.UniqueConstraint("id", "checkout_id", "task_id", "capture_generation"),
        sa.ForeignKeyConstraint(
            ["task_id", "checkout_id"],
            [
                "checkout_tasks.id",
                "checkout_tasks.checkout_id",
            ],
            name="fk_checkout_photos_task", ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["id", "storage_key", "upload_context", "checkout_id", "task_id", "capture_generation"],
            [
                "media_uploads.media_id",
                "media_uploads.storage_key",
                "media_uploads.context",
                "media_uploads.checkout_id",
                "media_uploads.checkout_task_id",
                "media_uploads.capture_generation",
            ],
            name="fk_checkout_photos_journal", ondelete="RESTRICT",
        ),
        sa.CheckConstraint(
            "size_bytes > 0 AND width > 0 AND height > 0 AND capture_generation > 0 AND "
            "sha256 ~ '^[0-9a-f]{64}$' AND content_type IN "
            "('image/jpeg','image/png','image/webp') AND (superseded_at IS NULL OR sealed_at "
            "IS NOT NULL)",
            name="photo",
        ),
        sa.CheckConstraint(
            "(upload_context = 'CHECK_CAPTURE' AND source = 'CAMERA' AND finding_id IS NULL "
            "AND capture_kind IS NOT NULL AND (capture_kind = 'REPEAT' OR (capture_kind = "
            "'CONTEXT' AND capture_note IS NOT NULL))) OR (upload_context = 'CHECK_EVIDENCE' "
            "AND source IN ('CAMERA','GALLERY') AND finding_id IS NOT NULL AND capture_kind "
            "IS NULL AND sealed_at IS NOT NULL AND superseded_at IS NULL)",
            name="context",
        ),
    )
    op.create_table(
        "checkout_findings",
        sa.Column(
            "id", sa.Uuid(), primary_key=True,
        ),
        sa.Column(
            "checkout_id", sa.Uuid(), nullable=False,
        ),
        sa.Column(
            "task_id", sa.Uuid(), nullable=False,
        ),
        sa.Column(
            "capture_generation", sa.Integer(), nullable=False,
        ),
        sa.Column(
            "photo_id", sa.Uuid(), nullable=False,
        ),
        sa.Column(
            "created_by_user_id", sa.Uuid(),
            sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False,
        ),
        sa.Column(
            "description", sa.Text(), nullable=False,
        ),
        sa.Column(
            "observed_condition", sa.Text(), nullable=True,
        ),
        sa.Column(
            "state", sa.Text(), nullable=False,
        ),
        sa.Column(
            "owner_position", JSONB(none_as_null=True), nullable=True,
        ),
        sa.Column(
            "tenant_position", JSONB(none_as_null=True), nullable=True,
        ),
        sa.Column(
            "proposal_event_id", sa.Uuid(),
            sa.ForeignKey("checkout_events.id", ondelete="RESTRICT"), nullable=True,
        ),
        sa.Column(
            "disagreement_reason", sa.Text(), nullable=True,
        ),
        sa.UniqueConstraint("id", "checkout_id", "task_id", "capture_generation"),
        sa.ForeignKeyConstraint(
            ["photo_id", "checkout_id", "task_id", "capture_generation"],
            [
                "checkout_photos.id",
                "checkout_photos.checkout_id",
                "checkout_photos.task_id",
                "checkout_photos.capture_generation",
            ],
            name="fk_checkout_findings_pair", ondelete="RESTRICT",
        ),
        sa.CheckConstraint(
            "state IN "
            "('PENDING_OWNER','PENDING_TENANT','DISPUTED','AGREED', "
            "'DISAGREEMENT','SUPERSEDED') AND char_length(description) BETWEEN 1 AND 2000 AND "
            "(state = 'SUPERSEDED' OR ((state = 'PENDING_OWNER') = (owner_position IS NULL) "
            "AND (owner_position IS NULL) = (proposal_event_id IS NULL) AND (state IN "
            "('PENDING_OWNER','PENDING_TENANT')) = (tenant_position IS NULL) AND (state = "
            "'DISAGREEMENT') = (disagreement_reason IS NOT NULL)))",
            name="state",
        ),
        sa.CheckConstraint(
            "owner_position IS NULL OR (owner_position ? 'deduction_minor' AND "
            "CAST(owner_position->>'deduction_minor' AS bigint) >= 0 AND "
            "(owner_position->>'classification' = 'DAMAGE' OR "
            "CAST(owner_position->>'deduction_minor' AS bigint) = 0))",
            name="amount",
        ),
    )

    op.create_index(
        "uq_checkout_photos_current", "checkout_photos", ["task_id"], unique=True,
        postgresql_where=sa.text("finding_id IS NULL AND superseded_at IS NULL"),
    )
    op.create_foreign_key(
        "fk_act_checkout", "act_revisions", "checkouts", ["checkout_id"], ["id"],
        ondelete="RESTRICT",
    )
    op.create_foreign_key(
        "fk_upload_checkout", "media_uploads", "checkout_tasks",
        ["checkout_task_id", "checkout_id"], ["id", "checkout_id"], ondelete="RESTRICT",
    )
    for table, name, finding, task in (
        ("media_uploads", "fk_upload_finding", "checkout_finding_id", "checkout_task_id"),
        ("checkout_photos", "fk_checkout_evidence", "finding_id", "task_id"),
    ):
        op.create_foreign_key(
            name, table, "checkout_findings", [finding, "checkout_id", task, "capture_generation"],
            ["id", "checkout_id", "task_id", "capture_generation"], ondelete="RESTRICT",
        )
    op.create_foreign_key(
        "fk_move_out_item", "item_observations", "act_revisions", ["move_out_revision_id"],
        ["id"], ondelete="RESTRICT",
    )
    op.create_unique_constraint(
        "uq_move_out_item", "item_observations", ["move_out_revision_id", "inventory_item_id"],
    )


def downgrade():
    op.execute("""
        DO $$ BEGIN
        IF EXISTS (SELECT 1 FROM checkouts)
        OR EXISTS (SELECT 1 FROM acts WHERE kind = 'MOVE_OUT')
        OR EXISTS (SELECT 1 FROM item_observations WHERE kind = 'MOVE_OUT')
        OR EXISTS (SELECT 1 FROM media_uploads WHERE checkout_id IS NOT NULL)
        THEN RAISE EXCEPTION 'Нельзя удалить историю выезда';
        END IF;
        END $$;
    """)
    op.drop_constraint("fk_upload_checkout", "media_uploads")
    op.drop_constraint("fk_upload_finding", "media_uploads")
    op.drop_constraint("fk_checkout_evidence", "checkout_photos")
    op.drop_constraint("fk_act_checkout", "act_revisions")
    op.drop_constraint("fk_move_out_item", "item_observations")
    op.drop_constraint("uq_move_out_item", "item_observations")
    op.drop_table("checkout_findings")
    op.drop_table("checkout_photos")
    op.drop_table("checkout_events")
    op.drop_table("checkout_tasks")
    op.drop_table("checkouts")
    op.drop_index("ix_media_checkout", table_name="media_uploads")
    op.drop_constraint("uq_checkout_upload", "media_uploads")
    op.drop_constraint(op.f("ck_media_uploads_context_target"), "media_uploads", type_="check")
    op.drop_constraint(op.f("ck_item_observations_observation_source"), "item_observations")
    op.drop_constraint(op.f("ck_act_revisions_revision_state"), "act_revisions", type_="check")
    op.drop_constraint(op.f("ck_act_revisions_source"), "act_revisions", type_="check")
    op.drop_constraint(op.f("ck_acts_kind"), "acts", type_="check")
    op.drop_constraint(op.f("ck_item_observations_kind"), "item_observations", type_="check")
    op.drop_column("media_uploads", "checkout_id")
    op.drop_column("media_uploads", "checkout_task_id")
    op.drop_column("media_uploads", "checkout_finding_id")
    op.drop_column("media_uploads", "capture_generation")
    op.drop_column("item_observations", "move_out_revision_id")
    op.drop_column("act_revisions", "checkout_id")
    op.drop_column("act_revisions", "checkout_version")
    op.drop_column("act_revisions", "finalized_checkout_version")
    op.drop_constraint("fk_act_source", "act_revisions")
    op.drop_column("act_revisions", "kind")
    op.alter_column("act_revisions", "review_id", nullable=False)
    op.drop_constraint("uq_act_source", "acts")
    op.alter_column("acts", "kind", type_=sa.String(7))
    op.create_check_constraint(
        op.f("ck_media_uploads_context_target"), "media_uploads",
        "(inspection_id IS NULL AND inspection_task_id IS NULL AND "
        "((maintenance_request_id IS NULL AND ((context = 'ORIGINAL' AND review_id IS "
        "NULL AND reserved_item_id IS NULL) OR (context = 'REVIEW_DISPUTE' AND "
        "target_kind = 'ITEM' AND review_id IS NOT NULL AND reserved_item_id IS NULL) OR "
        "(context = 'REVIEW_ADDITION' AND target_kind = 'ROOM' AND review_id IS NOT NULL "
        "AND reserved_item_id IS NOT NULL))) OR (context IN "
        "('MAINT_BEFORE','MAINT_AFTER') AND target_kind = 'ITEM' AND "
        "maintenance_request_id IS NOT NULL AND review_id IS NULL AND reserved_item_id IS "
        "NULL))) OR (context = 'INSPECTION' AND inspection_id IS NOT NULL AND "
        "inspection_task_id IS NOT NULL AND review_id IS NULL AND reserved_item_id IS "
        "NULL AND maintenance_request_id IS NULL)",
    )
    op.create_check_constraint(
        op.f("ck_item_observations_observation_source"), "item_observations",
        "(kind IN ('ISSUE_REPORTED','REPAIR_RESULT') AND maintenance_request_id IS NOT "
        "NULL AND event_id IS NOT NULL AND inspection_id IS NULL AND inspection_event_id "
        "IS NULL) OR (kind = 'INSPECTION_RESULT' AND inspection_id IS NOT NULL AND "
        "inspection_event_id IS NOT NULL AND maintenance_request_id IS NULL AND event_id "
        "IS NULL AND condition IS NOT NULL)",
    )
    op.create_check_constraint(
        op.f("ck_act_revisions_revision_state"), "act_revisions",
        "(state = 'SIGNED' AND signed_at IS NOT NULL AND finalized_inventory_revision IS "
        "NOT NULL AND finalized_inventory_revision > inventory_revision AND superseded_at "
        "IS NULL) OR (state = 'SUPERSEDED' AND superseded_at IS NOT NULL AND signed_at IS "
        "NULL AND finalized_inventory_revision IS NULL) OR (state = 'PREPARED' AND "
        "signed_at IS NULL AND superseded_at IS NULL AND finalized_inventory_revision IS "
        "NULL)",
    )
    op.create_check_constraint(
        op.f("ck_acts_kind"), "acts",
        "kind IN ('MOVE_IN')",
    )
    op.create_check_constraint(
        op.f("ck_item_observations_kind"), "item_observations",
        "kind IN ('INSPECTION_RESULT','ISSUE_REPORTED','REPAIR_RESULT')",
    )
