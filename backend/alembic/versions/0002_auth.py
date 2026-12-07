"""Таблицы одноразовых кодов, сессий и лимитов авторизации."""

import sqlalchemy as sa

from alembic import op

revision = "0002_auth"
down_revision = "0001_domain"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "auth_challenges",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("phone_e164", sa.String(16), nullable=False),
        sa.Column(
            "purpose", sa.String(32), server_default="LOGIN", nullable=False,
        ),
        sa.Column("channel", sa.String(16), server_default="SMS", nullable=False),
        sa.Column("provider", sa.String(64), nullable=False),
        sa.Column("provider_request_id", sa.String(128)),
        sa.Column("code_hmac", sa.LargeBinary(), nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False,
        ),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("attempts_used", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("max_attempts", sa.Integer(), nullable=False),
        sa.Column("delivery_status", sa.String(16), server_default="PENDING", nullable=False),
        sa.Column("last_sent_at", sa.DateTime(timezone=True)),
        sa.Column("consumed_at", sa.DateTime(timezone=True)),
        sa.Column("invalidated_at", sa.DateTime(timezone=True)),
        sa.CheckConstraint(
            "phone_e164 ~ '^[+][1-9][0-9]{1,14}$'", name=op.f("ck_auth_challenges_phone_format"),
        ),
        sa.CheckConstraint("purpose IN ('LOGIN')", name=op.f("ck_auth_challenges_purpose")),
        sa.CheckConstraint(
            "channel IN ('SMS', 'TELEGRAM')", name=op.f("ck_auth_challenges_channel"),
        ),
        sa.CheckConstraint(
            "delivery_status IN ('PENDING', 'SENT', 'FAILED', 'UNKNOWN')",
            name=op.f("ck_auth_challenges_delivery_status"),
        ),
        sa.CheckConstraint(
            "octet_length(code_hmac) = 32", name=op.f("ck_auth_challenges_code_hmac_length"),
        ),
        sa.CheckConstraint("expires_at > created_at", name=op.f("ck_auth_challenges_valid_expiry")),
        sa.CheckConstraint(
            "max_attempts > 0", name=op.f("ck_auth_challenges_positive_max_attempts"),
        ),
        sa.CheckConstraint(
            "attempts_used BETWEEN 0 AND max_attempts",
            name=op.f("ck_auth_challenges_valid_attempts"),
        ),
        sa.CheckConstraint(
            "consumed_at IS NULL OR invalidated_at IS NULL",
            name=op.f("ck_auth_challenges_single_close"),
        ),
    )
    op.create_index(
        "ix_auth_challenges_phone_purpose_created",
        "auth_challenges",
        ["phone_e164", "purpose", "created_at"],
    )
    op.create_index("ix_auth_challenges_expires_at", "auth_challenges", ["expires_at"])
    op.create_index(
        "uq_auth_challenges_open_phone_purpose",
        "auth_challenges",
        ["phone_e164", "purpose"],
        unique=True,
        postgresql_where=sa.text("consumed_at IS NULL AND invalidated_at IS NULL"),
    )

    op.create_table(
        "auth_sessions",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("refresh_token_hash", sa.LargeBinary(), nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False,
        ),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("last_used_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("revoked_at", sa.DateTime(timezone=True)),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"],
            name=op.f("fk_auth_sessions_user_id_users"), ondelete="RESTRICT",
        ),
        sa.UniqueConstraint("refresh_token_hash", name=op.f("uq_auth_sessions_refresh_token_hash")),
        sa.CheckConstraint(
            "octet_length(refresh_token_hash) = 32",
            name=op.f("ck_auth_sessions_refresh_hash_length"),
        ),
        sa.CheckConstraint("expires_at > created_at", name=op.f("ck_auth_sessions_valid_expiry")),
        sa.CheckConstraint(
            "last_used_at >= created_at", name=op.f("ck_auth_sessions_valid_last_use"),
        ),
    )
    op.create_index("ix_auth_sessions_user_id", "auth_sessions", ["user_id"])
    op.create_index("ix_auth_sessions_expires_at", "auth_sessions", ["expires_at"])

    op.create_table(
        "auth_rate_limits",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("scope", sa.String(32), nullable=False),
        sa.Column("subject_hmac", sa.LargeBinary(), nullable=False),
        sa.Column("window_start", sa.DateTime(timezone=True), nullable=False),
        sa.Column("window_end", sa.DateTime(timezone=True), nullable=False),
        sa.Column("requests_count", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.UniqueConstraint(
            "scope", "subject_hmac", "window_start",
            name=op.f("uq_auth_rate_limits_scope_subject_hmac_window_start"),
        ),
        sa.CheckConstraint(
            "octet_length(subject_hmac) = 32", name=op.f("ck_auth_rate_limits_subject_hmac_length"),
        ),
        sa.CheckConstraint(
            "window_end > window_start", name=op.f("ck_auth_rate_limits_valid_window"),
        ),
        sa.CheckConstraint(
            "requests_count >= 0", name=op.f("ck_auth_rate_limits_nonnegative_count"),
        ),
    )
    op.create_index("ix_auth_rate_limits_window_end", "auth_rate_limits", ["window_end"])


def downgrade() -> None:
    op.drop_table("auth_rate_limits")
    op.drop_table("auth_sessions")
    op.drop_table("auth_challenges")
