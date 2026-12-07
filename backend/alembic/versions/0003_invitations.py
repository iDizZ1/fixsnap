"""Приглашения в договор и лимиты запросов."""

import sqlalchemy as sa

from alembic import op

revision = "0003_invitations"
down_revision = "0002_auth"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "contract_invitations",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("contract_id", sa.Uuid(), nullable=False),
        sa.Column("created_by_user_id", sa.Uuid(), nullable=False),
        sa.Column("recipient_phone_e164", sa.String(16), nullable=False),
        sa.Column("token_hash", sa.LargeBinary(), nullable=False),
        sa.Column("code_hmac", sa.LargeBinary(), nullable=False),
        sa.Column("status", sa.Enum(
            "PENDING", "ACCEPTED", "REVOKED", "EXPIRED",
            name=op.f("ck_contract_invitations_status"),
            native_enum=False, create_constraint=True, length=16,
        ), nullable=False, server_default="PENDING"),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("accepted_by_user_id", sa.Uuid()),
        sa.Column("accepted_at", sa.DateTime(timezone=True)),
        sa.Column("revoked_at", sa.DateTime(timezone=True)),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now(),
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now(),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_contract_invitations")),
        sa.ForeignKeyConstraint(
            ["contract_id"], ["contracts.id"], ondelete="RESTRICT",
            name=op.f("fk_contract_invitations_contract_id_contracts"),
        ),
        sa.ForeignKeyConstraint(
            ["created_by_user_id"], ["users.id"], ondelete="RESTRICT",
            name=op.f("fk_contract_invitations_created_by_user_id_users"),
        ),
        sa.ForeignKeyConstraint(
            ["accepted_by_user_id"], ["users.id"], ondelete="RESTRICT",
            name=op.f("fk_contract_invitations_accepted_by_user_id_users"),
        ),
        sa.UniqueConstraint("token_hash", name=op.f("uq_contract_invitations_token_hash")),
        sa.UniqueConstraint(
            "recipient_phone_e164", "code_hmac",
            name=op.f("uq_contract_invitations_recipient_phone_e164_code_hmac"),
        ),
        sa.CheckConstraint(
            "recipient_phone_e164 ~ '^[+][1-9][0-9]{1,14}$'",
            name=op.f("ck_contract_invitations_phone_format"),
        ),
        sa.CheckConstraint(
            "octet_length(token_hash) = 32", name=op.f("ck_contract_invitations_token_hash_length"),
        ),
        sa.CheckConstraint(
            "octet_length(code_hmac) = 32", name=op.f("ck_contract_invitations_code_hmac_length"),
        ),
        sa.CheckConstraint(
            "expires_at > created_at", name=op.f("ck_contract_invitations_expiry_order"),
        ),
        sa.CheckConstraint(
            "(status = 'ACCEPTED') = (accepted_by_user_id IS NOT NULL) AND "
            "(status = 'ACCEPTED') = (accepted_at IS NOT NULL)",
            name=op.f("ck_contract_invitations_acceptance_fields"),
        ),
        sa.CheckConstraint(
            "(status = 'REVOKED') = (revoked_at IS NOT NULL)",
            name=op.f("ck_contract_invitations_revocation_field"),
        ),
        sa.CheckConstraint(
            "accepted_at >= created_at AND accepted_at < expires_at",
            name=op.f("ck_contract_invitations_acceptance_order"),
        ),
        sa.CheckConstraint(
            "revoked_at >= created_at", name=op.f("ck_contract_invitations_revocation_order"),
        ),
    )
    op.create_index(
        "uq_contract_invitations_pending_contract", "contract_invitations", ["contract_id"],
        unique=True, postgresql_where=sa.text("status = 'PENDING'"),
    )
    op.create_index(
        "ix_contract_invitations_contract_created", "contract_invitations",
        ["contract_id", "created_at"],
    )
    for column in ("expires_at", "created_by_user_id", "accepted_by_user_id"):
        op.create_index(f"ix_contract_invitations_{column}", "contract_invitations", [column])

    op.create_table(
        "invitation_rate_limits",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("scope", sa.Enum(
            "ISSUE_USER", "ISSUE_CONTRACT", "REDEEM_USER", "REDEEM_PHONE", "REDEEM_IP",
            native_enum=False, length=32, create_constraint=True,
            name=op.f("ck_invitation_rate_limits_scope"),
        ), nullable=False),
        sa.Column("subject_hmac", sa.LargeBinary(), nullable=False),
        sa.Column("window_start", sa.DateTime(timezone=True), nullable=False),
        sa.Column("window_end", sa.DateTime(timezone=True), nullable=False),
        sa.Column("requests_count", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_invitation_rate_limits")),
        sa.UniqueConstraint(
            "scope", "subject_hmac", "window_start",
            name=op.f("uq_invitation_rate_limits_scope_subject_hmac_window_start"),
        ),
        sa.CheckConstraint(
            "requests_count >= 0", name=op.f("ck_invitation_rate_limits_nonnegative_count"),
        ),
        sa.CheckConstraint(
            "window_end > window_start", name=op.f("ck_invitation_rate_limits_window_order"),
        ),
        sa.CheckConstraint(
            "octet_length(subject_hmac) = 32",
            name=op.f("ck_invitation_rate_limits_subject_hmac_length"),
        ),
    )
    op.create_index(
        "ix_invitation_rate_limits_window_end", "invitation_rate_limits", ["window_end"],
    )


def downgrade() -> None:
    op.drop_table("invitation_rate_limits")
    op.drop_table("contract_invitations")
