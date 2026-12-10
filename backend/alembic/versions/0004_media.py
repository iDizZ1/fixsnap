"""Фотографии описи и долговременный журнал загрузок."""

import sqlalchemy as sa

from alembic import op

revision = "0004_media"
down_revision = "0003_invitations"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "media_uploads",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("actor_id", sa.Uuid(), nullable=False),
        sa.Column("client_upload_id", sa.Uuid(), nullable=False),
        sa.Column("target_kind", sa.Enum(
            "ROOM", "ITEM", native_enum=False, create_constraint=True,
            name=op.f("ck_media_uploads_target_kind"),
        ), nullable=False),
        sa.Column("target_id", sa.Uuid(), nullable=False),
        sa.Column("contract_id", sa.Uuid(), nullable=False),
        sa.Column("request_hash", sa.String(64), nullable=False),
        sa.Column("storage_key", sa.Text(), nullable=False),
        sa.Column("media_id", sa.Uuid(), nullable=False),
        sa.Column("state", sa.Enum(
            "PENDING", "READY", "CLEANUP_PENDING", "DELETED",
            native_enum=False, create_constraint=True, name=op.f("ck_media_uploads_state"),
        ), nullable=False),
        sa.Column("result_revision", sa.BigInteger()),
        sa.Column("reserved_size_bytes", sa.BigInteger(), nullable=False),
        sa.Column("expected_sha256", sa.String(64), nullable=False),
        sa.Column("write_outcome", sa.Enum(
            "UNCONFIRMED", "CONFIRMED", "UNKNOWN", "REJECTED", "KEY_CONFLICT",
            native_enum=False, create_constraint=True, name=op.f("ck_media_uploads_write_outcome"),
        ), nullable=False),
        sa.Column("attempt_token", sa.Uuid(), nullable=False),
        sa.Column("cleanup_claim_id", sa.Uuid()),
        sa.Column("cleanup_blocked", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("lease_until", sa.DateTime(timezone=True)),
        sa.Column("next_cleanup_at", sa.DateTime(timezone=True)),
        sa.Column("cleanup_attempts", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(),
                  nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(),
                  nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_media_uploads")),
        sa.ForeignKeyConstraint(
            ["actor_id"], ["users.id"], ondelete="RESTRICT",
            name=op.f("fk_media_uploads_actor_id_users"),
        ),
        sa.ForeignKeyConstraint(
            ["contract_id"], ["contracts.id"], ondelete="RESTRICT",
            name=op.f("fk_media_uploads_contract_id_contracts"),
        ),
        sa.UniqueConstraint(
            "actor_id", "client_upload_id", name=op.f("uq_media_uploads_actor_id_client_upload_id"),
        ),
        sa.UniqueConstraint("storage_key", name=op.f("uq_media_uploads_storage_key")),
        sa.UniqueConstraint("media_id", name=op.f("uq_media_uploads_media_id")),
        sa.UniqueConstraint(
            "media_id", "storage_key", name=op.f("uq_media_uploads_media_id_storage_key"),
        ),
        sa.CheckConstraint(
            "reserved_size_bytes > 0",
            name=op.f("ck_media_uploads_positive_reserved_size"),
        ),
        sa.CheckConstraint(
            "expected_sha256 ~ '^[0-9a-f]{64}$'",
            name=op.f("ck_media_uploads_expected_sha256_format"),
        ),
        sa.CheckConstraint(
            "request_hash ~ '^[0-9a-f]{64}$'",
            name=op.f("ck_media_uploads_request_hash_format"),
        ),
        sa.CheckConstraint(
            "result_revision IS NULL OR result_revision >= 1",
            name=op.f("ck_media_uploads_positive_result_revision"),
        ),
        sa.CheckConstraint(
            "cleanup_attempts >= 0",
            name=op.f("ck_media_uploads_nonnegative_cleanup_attempts"),
        ),
        sa.CheckConstraint(
            "state <> 'READY' OR (result_revision IS NOT NULL AND write_outcome = "
            "'CONFIRMED' AND next_cleanup_at IS NULL AND cleanup_claim_id IS NULL AND "
            "lease_until IS NULL AND NOT cleanup_blocked)",
            name=op.f("ck_media_uploads_ready_result")),
        sa.CheckConstraint(
            "state <> 'PENDING' OR lease_until IS NOT NULL",
            name=op.f("ck_media_uploads_pending_lease"),
        ),
    )
    op.create_index("ix_media_uploads_state_lease", "media_uploads", ["state", "lease_until"])
    op.create_index("ix_media_uploads_state_cleanup", "media_uploads", ["state", "next_cleanup_at"])
    op.create_index("ix_media_uploads_contract_state", "media_uploads", ["contract_id", "state"])

    op.create_table(
        "media_files",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("inventory_room_id", sa.Uuid()),
        sa.Column("inventory_item_id", sa.Uuid()),
        sa.Column("uploaded_by_user_id", sa.Uuid(), nullable=False),
        sa.Column("storage_key", sa.Text(), nullable=False),
        sa.Column("content_type", sa.Text(), nullable=False),
        sa.Column("size_bytes", sa.BigInteger(), nullable=False),
        sa.Column("sha256", sa.String(64), nullable=False),
        sa.Column("width", sa.Integer(), nullable=False),
        sa.Column("height", sa.Integer(), nullable=False),
        sa.Column("source", sa.Enum(
            "CAMERA", "GALLERY", native_enum=False, create_constraint=True,
            name=op.f("ck_media_files_source"),
        ), nullable=False),
        sa.Column("captured_at", sa.DateTime(timezone=True)),
        sa.Column("received_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("angle_key", sa.Text()),
        sa.Column("latitude", sa.Numeric()),
        sa.Column("longitude", sa.Numeric()),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(),
                  nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(),
                  nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_media_files")),
        sa.ForeignKeyConstraint(
            ["inventory_room_id"], ["inventory_rooms.id"], ondelete="RESTRICT",
            name=op.f("fk_media_files_inventory_room_id_inventory_rooms"),
        ),
        sa.ForeignKeyConstraint(
            ["inventory_item_id"], ["inventory_items.id"], ondelete="RESTRICT",
            name=op.f("fk_media_files_inventory_item_id_inventory_items"),
        ),
        sa.ForeignKeyConstraint(
            ["uploaded_by_user_id"], ["users.id"], ondelete="RESTRICT",
            name=op.f("fk_media_files_uploaded_by_user_id_users"),
        ),
        sa.ForeignKeyConstraint(
            ["id", "storage_key"], ["media_uploads.media_id", "media_uploads.storage_key"],
            ondelete="RESTRICT", name=op.f("fk_media_files_id_storage_key_media_uploads"),
        ),
        sa.UniqueConstraint("storage_key", name=op.f("uq_media_files_storage_key")),
        sa.CheckConstraint(
            "(inventory_room_id IS NOT NULL) <> (inventory_item_id IS NOT NULL)",
            name=op.f("ck_media_files_one_target"),
        ),
        sa.CheckConstraint("size_bytes > 0", name=op.f("ck_media_files_positive_size")),
        sa.CheckConstraint(
            "width > 0 AND height > 0",
            name=op.f("ck_media_files_positive_dimensions"),
        ),
        sa.CheckConstraint(
            "sha256 ~ '^[0-9a-f]{64}$'",
            name=op.f("ck_media_files_sha256_format"),
        ),
        sa.CheckConstraint(
            "content_type IN ('image/jpeg', 'image/png', 'image/webp')",
            name=op.f("ck_media_files_content_type"),
        ),
        sa.CheckConstraint(
            "char_length(angle_key) <= 64",
            name=op.f("ck_media_files_angle_length"),
        ),
        sa.CheckConstraint(
            "(latitude IS NULL AND longitude IS NULL) OR (latitude IS NOT NULL AND longitude "
            "IS NOT NULL AND latitude BETWEEN -90 AND 90 AND longitude BETWEEN -180 AND 180)",
            name=op.f("ck_media_files_coordinate_pair")),
    )
    op.create_index(
        "ix_media_files_room_received", "media_files", ["inventory_room_id", "received_at", "id"],
    )
    op.create_index(
        "ix_media_files_item_received", "media_files", ["inventory_item_id", "received_at", "id"],
    )
    op.create_index("ix_media_files_uploaded_by_user_id", "media_files", ["uploaded_by_user_id"])


def downgrade() -> None:
    op.drop_table("media_files")
    op.drop_table("media_uploads")
