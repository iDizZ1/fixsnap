"""Акты заезда и отдельные запросы подписи."""

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision = "0006_acts"
down_revision = "0005_reviews"
branch_labels = None
depends_on = None


def _enum(name: str, *values: str, length: int | None = None) -> sa.Enum:
    return sa.Enum(
        *values, native_enum=False, create_constraint=True, name=op.f(name),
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
        "acts",
        sa.Column("contract_id", sa.Uuid(), nullable=False),
        sa.Column("kind", _enum("ck_acts_kind", "MOVE_IN"), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        *_timestamps(),
        sa.ForeignKeyConstraint(
            ["contract_id"], ["contracts.id"], name=op.f("fk_acts_contract_id_contracts"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_acts")),
        sa.UniqueConstraint("contract_id", "kind", name=op.f("uq_acts_contract_id_kind")),
    )
    op.create_table(
        "act_revisions",
        sa.Column("act_id", sa.Uuid(), nullable=False),
        sa.Column("review_id", sa.Uuid(), nullable=False),
        sa.Column("revision_number", sa.Integer(), nullable=False),
        sa.Column("inventory_revision", sa.BigInteger(), nullable=False),
        sa.Column("sha256", sa.String(64), nullable=False),
        sa.Column("snapshot", postgresql.JSONB(), nullable=False),
        sa.Column("state", _enum("ck_act_revisions_state", "PREPARED", "SUPERSEDED", "SIGNED"),
                  nullable=False),
        sa.Column("signed_at", sa.DateTime(timezone=True)),
        sa.Column("superseded_at", sa.DateTime(timezone=True)),
        sa.Column("finalized_inventory_revision", sa.BigInteger()),
        sa.Column("id", sa.Uuid(), nullable=False),
        *_timestamps(),
        sa.CheckConstraint(
            "(state = 'SIGNED' AND signed_at IS NOT NULL AND "
            "finalized_inventory_revision IS NOT NULL AND "
            "finalized_inventory_revision > inventory_revision AND superseded_at IS NULL) OR "
            "(state = 'SUPERSEDED' AND superseded_at IS NOT NULL AND signed_at IS NULL AND "
            "finalized_inventory_revision IS NULL) OR "
            "(state = 'PREPARED' AND signed_at IS NULL AND superseded_at IS NULL AND "
            "finalized_inventory_revision IS NULL)", name=op.f("ck_act_revisions_revision_state"),
        ),
        sa.CheckConstraint("jsonb_typeof(snapshot) = 'object'",
                           name=op.f("ck_act_revisions_snapshot_object")),
        sa.CheckConstraint("sha256 ~ '^[0-9a-f]{64}$'",
                           name=op.f("ck_act_revisions_sha256_format")),
        sa.CheckConstraint("inventory_revision >= 1",
                           name=op.f("ck_act_revisions_positive_inventory_revision")),
        sa.CheckConstraint("revision_number > 0", name=op.f("ck_act_revisions_positive_number")),
        sa.ForeignKeyConstraint(
            ["act_id"], ["acts.id"], name=op.f("fk_act_revisions_act_id_acts"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["review_id"], ["inventory_reviews.id"],
            name=op.f("fk_act_revisions_review_id_inventory_reviews"), ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_act_revisions")),
        sa.UniqueConstraint("act_id", "revision_number",
                            name=op.f("uq_act_revisions_act_id_revision_number")),
    )
    op.create_index("ix_act_revisions_review_id", "act_revisions", ["review_id"])
    op.create_index(
        "uq_act_revisions_current", "act_revisions", ["act_id"], unique=True,
        postgresql_where=sa.text("state IN ('PREPARED', 'SIGNED')"),
    )
    op.create_table(
        "act_signature_challenges",
        sa.Column("revision_id", sa.Uuid(), nullable=False),
        sa.Column("actor_id", sa.Uuid(), nullable=False),
        sa.Column("code_hmac", sa.LargeBinary(), nullable=False),
        sa.Column("delivery_status", _enum(
            "ck_act_signature_challenges_delivery_status", "PENDING", "SENT", "FAILED", "UNKNOWN",
            length=16,
        ), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("attempts_used", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("max_attempts", sa.Integer(), nullable=False),
        sa.Column("consumed_at", sa.DateTime(timezone=True)),
        sa.Column("invalidated_at", sa.DateTime(timezone=True)),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.CheckConstraint("consumed_at IS NULL OR delivery_status = 'SENT'",
                           name=op.f("ck_act_signature_challenges_consumed_sent")),
        sa.CheckConstraint("attempts_used BETWEEN 0 AND max_attempts",
                           name=op.f("ck_act_signature_challenges_valid_attempts")),
        sa.CheckConstraint("consumed_at IS NULL OR invalidated_at IS NULL",
                           name=op.f("ck_act_signature_challenges_single_close")),
        sa.CheckConstraint("expires_at > created_at",
                           name=op.f("ck_act_signature_challenges_valid_expiry")),
        sa.CheckConstraint("max_attempts > 0",
                           name=op.f("ck_act_signature_challenges_positive_max_attempts")),
        sa.CheckConstraint("octet_length(code_hmac) = 32",
                           name=op.f("ck_act_signature_challenges_code_hmac_length")),
        sa.ForeignKeyConstraint(
            ["actor_id"], ["users.id"], name=op.f("fk_act_signature_challenges_actor_id_users"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["revision_id"], ["act_revisions.id"],
            name=op.f("fk_act_signature_challenges_revision_id_act_revisions"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_act_signature_challenges")),
        sa.UniqueConstraint("id", "revision_id", "actor_id",
                            name=op.f("uq_act_signature_challenges_id_revision_id_actor_id")),
    )
    op.create_index(
        "ix_act_signature_challenges_actor_created", "act_signature_challenges",
        ["actor_id", "created_at"],
    )
    op.create_index(
        "uq_act_signature_challenges_open", "act_signature_challenges", ["revision_id", "actor_id"],
        unique=True, postgresql_where=sa.text("consumed_at IS NULL AND invalidated_at IS NULL"),
    )
    op.create_table(
        "act_signatures",
        sa.Column("revision_id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("role", _enum("ck_act_signatures_role", "OWNER", "TENANT"), nullable=False),
        sa.Column("challenge_id", sa.Uuid(), nullable=False),
        sa.Column("signed_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("revoked_at", sa.DateTime(timezone=True)),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.CheckConstraint("revoked_at >= signed_at",
                           name=op.f("ck_act_signatures_revocation_order")),
        sa.ForeignKeyConstraint(
            ["challenge_id", "revision_id", "user_id"],
            ["act_signature_challenges.id", "act_signature_challenges.revision_id",
             "act_signature_challenges.actor_id"],
            name=op.f(
                "fk_act_signatures_challenge_id_revision_id_user_id_act_signature_challenges",
            ),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["revision_id"], ["act_revisions.id"],
            name=op.f("fk_act_signatures_revision_id_act_revisions"), ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name=op.f("fk_act_signatures_user_id_users"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_act_signatures")),
        sa.UniqueConstraint("challenge_id", name=op.f("uq_act_signatures_challenge_id")),
    )
    op.create_index("ix_act_signatures_revision_id", "act_signatures", ["revision_id"])
    for column in ("role", "user_id"):
        suffix = "role" if column == "role" else "user"
        op.create_index(
            f"uq_act_signatures_active_{suffix}", "act_signatures", ["revision_id", column],
            unique=True, postgresql_where=sa.text("revoked_at IS NULL"),
        )


def downgrade() -> None:
    # Нельзя потерять действующие подписи и подписанный снимок при откате.
    op.execute("""
        DO $$ BEGIN
            IF EXISTS (SELECT 1 FROM act_revisions WHERE state = 'SIGNED')
                OR EXISTS (SELECT 1 FROM act_signatures WHERE revoked_at IS NULL) THEN
                RAISE EXCEPTION 'Cannot downgrade acts with active signatures';
            END IF;
        END $$;
    """)
    op.drop_table("act_signatures")
    op.drop_table("act_signature_challenges")
    op.drop_table("act_revisions")
    op.drop_table("acts")
