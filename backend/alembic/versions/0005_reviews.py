"""Раунды согласования, позиции сторон и неизменяемые доказательства."""

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision = "0005_reviews"
down_revision = "0004_media"
branch_labels = None
depends_on = None


def _enum(name: str, *values: str) -> sa.Enum:
    return sa.Enum(*values, native_enum=False, create_constraint=True, name=op.f(name))


def _timestamps() -> tuple[sa.Column, ...]:
    return (
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(),
                  nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(),
                  nullable=False),
    )


def upgrade() -> None:
    op.create_table(
        "inventory_reviews",
        sa.Column("inventory_id", sa.Uuid(), nullable=False),
        sa.Column("round_number", sa.Integer(), nullable=False),
        sa.Column("state", _enum("ck_inventory_reviews_state", "OPEN", "RETURNED"),
                  nullable=False),
        sa.Column("submitted_by_user_id", sa.Uuid(), nullable=False),
        sa.Column("submitted_revision", sa.BigInteger(), nullable=False),
        sa.Column("submitted_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("returned_by_user_id", sa.Uuid()),
        sa.Column("returned_at", sa.DateTime(timezone=True)),
        sa.Column("return_reason", sa.Text()),
        sa.Column("rooms_snapshot", postgresql.JSONB(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        *_timestamps(),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_inventory_reviews")),
        sa.ForeignKeyConstraint(
            ["inventory_id"], ["inventories.id"], ondelete="RESTRICT",
            name=op.f("fk_inventory_reviews_inventory_id_inventories"),
        ),
        sa.ForeignKeyConstraint(
            ["submitted_by_user_id"], ["users.id"], ondelete="RESTRICT",
            name=op.f("fk_inventory_reviews_submitted_by_user_id_users"),
        ),
        sa.ForeignKeyConstraint(
            ["returned_by_user_id"], ["users.id"], ondelete="RESTRICT",
            name=op.f("fk_inventory_reviews_returned_by_user_id_users"),
        ),
        sa.UniqueConstraint(
            "inventory_id", "round_number",
            name=op.f("uq_inventory_reviews_inventory_id_round_number"),
        ),
        sa.CheckConstraint(
            "round_number > 0", name=op.f("ck_inventory_reviews_positive_round_number"),
        ),
        sa.CheckConstraint(
            "submitted_revision >= 1",
            name=op.f("ck_inventory_reviews_positive_submitted_revision"),
        ),
        sa.CheckConstraint(
            "(state = 'OPEN' AND returned_by_user_id IS NULL AND returned_at IS NULL AND "
            "return_reason IS NULL) OR (state = 'RETURNED' AND returned_by_user_id IS NOT NULL "
            "AND returned_at IS NOT NULL AND return_reason IS NOT NULL AND btrim(return_reason) "
            "<> '' AND char_length(return_reason) <= 500)",
            name=op.f("ck_inventory_reviews_return_state"),
        ),
    )
    op.create_index(
        "ix_inventory_reviews_open", "inventory_reviews", ["inventory_id"], unique=True,
        postgresql_where=sa.text("state = 'OPEN'"),
    )

    op.create_table(
        "item_reviews",
        sa.Column("review_id", sa.Uuid(), nullable=False),
        sa.Column("item_id", sa.Uuid(), nullable=False),
        sa.Column("room_id", sa.Uuid(), nullable=False),
        sa.Column("origin", _enum("ck_item_reviews_origin", "EXISTING_ITEM", "TENANT_ADDITION"),
                  nullable=False),
        sa.Column("status", _enum("ck_item_reviews_status", "PENDING", "CONFIRMED", "DISPUTED",
                                 "DISAGREEMENT"), nullable=False),
        sa.Column("baseline", postgresql.JSONB()),
        sa.Column("room_snapshot", postgresql.JSONB(), nullable=False),
        sa.Column("tenant_user_id", sa.Uuid()),
        sa.Column("tenant_decided_at", sa.DateTime(timezone=True)),
        sa.Column("tenant_comment", sa.Text()),
        sa.Column("proposed_changes", postgresql.JSONB()),
        sa.Column("owner_user_id", sa.Uuid()),
        sa.Column("resolved_at", sa.DateTime(timezone=True)),
        sa.Column("resolution", _enum("ck_item_reviews_resolution", "ACCEPT_CHANGE", "KEEP_AS_IS")),
        sa.Column("owner_comment", sa.Text()),
        sa.Column("id", sa.Uuid(), nullable=False),
        *_timestamps(),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_item_reviews")),
        sa.ForeignKeyConstraint(
            ["review_id"], ["inventory_reviews.id"], ondelete="RESTRICT",
            name=op.f("fk_item_reviews_review_id_inventory_reviews"),
        ),
        sa.ForeignKeyConstraint(
            ["tenant_user_id"], ["users.id"], ondelete="RESTRICT",
            name=op.f("fk_item_reviews_tenant_user_id_users"),
        ),
        sa.ForeignKeyConstraint(
            ["owner_user_id"], ["users.id"], ondelete="RESTRICT",
            name=op.f("fk_item_reviews_owner_user_id_users"),
        ),
        sa.UniqueConstraint("review_id", "item_id", name=op.f("uq_item_reviews_review_id_item_id")),
        sa.UniqueConstraint("id", "review_id", name=op.f("uq_item_reviews_id_review_id")),
        sa.CheckConstraint(
            "(origin = 'EXISTING_ITEM' AND baseline IS NOT NULL AND jsonb_typeof(baseline) = "
            "'object') OR (origin = 'TENANT_ADDITION' AND baseline IS NULL AND proposed_changes "
            "IS NOT NULL AND proposed_changes ? 'name' AND proposed_changes ? 'condition')",
            name=op.f("ck_item_reviews_baseline_origin"),
        ),
        sa.CheckConstraint(
            "(status = 'PENDING' AND origin = 'EXISTING_ITEM' AND tenant_user_id IS NULL AND "
            "tenant_decided_at IS NULL AND tenant_comment IS NULL AND proposed_changes IS NULL) "
            "OR (status <> 'PENDING' AND tenant_user_id IS NOT NULL AND tenant_decided_at IS "
            "NOT NULL AND (origin = 'TENANT_ADDITION' OR (status = 'CONFIRMED' AND resolution "
            "IS NULL AND tenant_comment IS NULL AND proposed_changes IS NULL) OR "
            "(tenant_comment IS NOT NULL AND btrim(tenant_comment) <> '')))",
            name=op.f("ck_item_reviews_tenant_position"),
        ),
        sa.CheckConstraint(
            "(resolution IS NULL AND status IN ('PENDING', 'CONFIRMED', 'DISPUTED') AND origin "
            "<> 'TENANT_ADDITION' AND owner_user_id IS NULL AND resolved_at IS NULL AND "
            "owner_comment IS NULL) OR (resolution IS NULL AND status = 'DISPUTED' AND origin = "
            "'TENANT_ADDITION' AND owner_user_id IS NULL AND resolved_at IS NULL AND "
            "owner_comment IS NULL) OR (resolution IS NOT NULL AND owner_user_id IS NOT NULL "
            "AND resolved_at IS NOT NULL AND ((resolution = 'ACCEPT_CHANGE' AND status = "
            "'CONFIRMED') OR (resolution = 'KEEP_AS_IS' AND status = 'DISAGREEMENT' AND "
            "owner_comment IS NOT NULL AND btrim(owner_comment) <> '')))",
            name=op.f("ck_item_reviews_owner_position"),
        ),
        sa.CheckConstraint(
            "char_length(tenant_comment) <= 2000 AND char_length(owner_comment) <= 2000",
            name=op.f("ck_item_reviews_comment_length"),
        ),
    )
    op.create_index("ix_item_reviews_review_status", "item_reviews", ["review_id", "status"])
    op.create_index("ix_item_reviews_review_room", "item_reviews", ["review_id", "room_id"])

    op.add_column("media_uploads", sa.Column("context", sa.String(15),
                                            server_default=sa.text("'ORIGINAL'"), nullable=False))
    op.add_column("media_uploads", sa.Column("review_id", sa.Uuid()))
    op.add_column("media_uploads", sa.Column("reserved_item_id", sa.Uuid()))
    op.create_foreign_key(
        op.f("fk_media_uploads_review_id_inventory_reviews"),
        "media_uploads", "inventory_reviews", ["review_id"], ["id"], ondelete="RESTRICT",
    )
    op.create_index("ix_media_uploads_review_id", "media_uploads", ["review_id"])
    op.create_unique_constraint(
        "uq_media_uploads_review_result", "media_uploads",
        ["media_id", "storage_key", "context", "review_id"],
    )
    op.create_unique_constraint(
        "uq_media_uploads_context", "media_uploads", ["media_id", "storage_key", "context"],
    )
    op.create_check_constraint(
        op.f("ck_media_uploads_context_target"), "media_uploads",
        "(context = 'ORIGINAL' AND review_id IS NULL AND reserved_item_id IS NULL) OR "
        "(context = 'REVIEW_DISPUTE' AND target_kind = 'ITEM' AND review_id IS NOT NULL AND "
        "reserved_item_id IS NULL) OR (context = 'REVIEW_ADDITION' AND target_kind = 'ROOM' "
        "AND review_id IS NOT NULL AND reserved_item_id IS NOT NULL)",
    )
    op.add_column(
        "media_files",
        sa.Column("upload_context", sa.String(15), server_default=sa.text("'ORIGINAL'"),
                  nullable=False),
    )
    op.create_check_constraint(
        op.f("ck_media_files_original_context"), "media_files", "upload_context = 'ORIGINAL'",
    )
    op.drop_constraint(
        op.f("fk_media_files_id_storage_key_media_uploads"), "media_files", type_="foreignkey",
    )
    op.create_foreign_key(
        op.f("fk_media_files_id_storage_key_media_uploads"), "media_files", "media_uploads",
        ["id", "storage_key", "upload_context"], ["media_id", "storage_key", "context"],
        ondelete="RESTRICT",
    )

    op.create_table(
        "review_evidence_files",
        sa.Column("item_review_id", sa.Uuid(), nullable=False),
        sa.Column("review_id", sa.Uuid(), nullable=False),
        sa.Column("context", sa.String(15), nullable=False),
        sa.Column("uploaded_by_user_id", sa.Uuid(), nullable=False),
        sa.Column("storage_key", sa.Text(), nullable=False),
        sa.Column("content_type", sa.Text(), nullable=False),
        sa.Column("size_bytes", sa.BigInteger(), nullable=False),
        sa.Column("sha256", sa.String(64), nullable=False),
        sa.Column("width", sa.Integer(), nullable=False),
        sa.Column("height", sa.Integer(), nullable=False),
        sa.Column("source", _enum("ck_review_evidence_files_source", "CAMERA", "GALLERY"),
                  nullable=False),
        sa.Column("captured_at", sa.DateTime(timezone=True)),
        sa.Column("received_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("angle_key", sa.Text()),
        sa.Column("latitude", sa.Numeric()),
        sa.Column("longitude", sa.Numeric()),
        sa.Column("id", sa.Uuid(), nullable=False),
        *_timestamps(),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_review_evidence_files")),
        sa.ForeignKeyConstraint(
            ["item_review_id", "review_id"], ["item_reviews.id", "item_reviews.review_id"],
            name=op.f("fk_review_evidence_files_item_review_id_review_id_item_reviews"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["id", "storage_key", "context", "review_id"],
            ["media_uploads.media_id", "media_uploads.storage_key", "media_uploads.context",
             "media_uploads.review_id"], name="fk_review_evidence_upload", ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["uploaded_by_user_id"], ["users.id"], ondelete="RESTRICT",
            name=op.f("fk_review_evidence_files_uploaded_by_user_id_users"),
        ),
        sa.UniqueConstraint(
            "item_review_id", name=op.f("uq_review_evidence_files_item_review_id"),
        ),
        sa.UniqueConstraint("storage_key", name=op.f("uq_review_evidence_files_storage_key")),
        sa.CheckConstraint(
            "context IN ('REVIEW_DISPUTE', 'REVIEW_ADDITION')",
            name=op.f("ck_review_evidence_files_review_context"),
        ),
        sa.CheckConstraint("size_bytes > 0", name=op.f("ck_review_evidence_files_positive_size")),
        sa.CheckConstraint("width > 0 AND height > 0",
                           name=op.f("ck_review_evidence_files_positive_dimensions")),
        sa.CheckConstraint("sha256 ~ '^[0-9a-f]{64}$'",
                           name=op.f("ck_review_evidence_files_sha256_format")),
        sa.CheckConstraint(
            "content_type IN ('image/jpeg', 'image/png', 'image/webp')",
            name=op.f("ck_review_evidence_files_content_type"),
        ),
        sa.CheckConstraint("char_length(angle_key) <= 64",
                           name=op.f("ck_review_evidence_files_angle_length")),
        sa.CheckConstraint(
            "(latitude IS NULL AND longitude IS NULL) OR (latitude IS NOT NULL AND longitude IS "
            "NOT NULL AND latitude BETWEEN -90 AND 90 AND longitude BETWEEN -180 AND 180)",
            name=op.f("ck_review_evidence_files_coordinate_pair"),
        ),
    )
    op.create_index(
        "ix_review_evidence_files_review_id", "review_evidence_files", ["review_id"],
    )


def downgrade() -> None:
    # Не оставляем IN_REVIEW без раунда. Откат выполнять с остановленными writers.
    op.execute("""
        DO $$
        BEGIN
            IF EXISTS (SELECT 1 FROM inventory_reviews WHERE state = 'OPEN')
               OR EXISTS (SELECT 1 FROM inventories WHERE status = 'IN_REVIEW') THEN
                RAISE EXCEPTION 'Cannot downgrade reviews while an inventory review is active'
                    USING ERRCODE = '55000';
            END IF;
        END;
        $$;
    """)
    op.drop_table("review_evidence_files")
    op.execute("DELETE FROM media_uploads WHERE context <> 'ORIGINAL'")
    op.drop_constraint(
        op.f("fk_media_files_id_storage_key_media_uploads"), "media_files", type_="foreignkey",
    )
    op.create_foreign_key(
        op.f("fk_media_files_id_storage_key_media_uploads"), "media_files", "media_uploads",
        ["id", "storage_key"], ["media_id", "storage_key"], ondelete="RESTRICT",
    )
    op.drop_constraint(op.f("ck_media_files_original_context"), "media_files", type_="check")
    op.drop_column("media_files", "upload_context")
    op.drop_constraint("uq_media_uploads_review_result", "media_uploads", type_="unique")
    op.drop_constraint("uq_media_uploads_context", "media_uploads", type_="unique")
    op.drop_constraint(op.f("ck_media_uploads_context_target"), "media_uploads", type_="check")
    op.drop_constraint(
        op.f("fk_media_uploads_review_id_inventory_reviews"), "media_uploads", type_="foreignkey",
    )
    op.drop_index("ix_media_uploads_review_id", table_name="media_uploads")
    op.drop_column("media_uploads", "reserved_item_id")
    op.drop_column("media_uploads", "review_id")
    op.drop_column("media_uploads", "context")
    op.drop_table("item_reviews")
    op.drop_table("inventory_reviews")
