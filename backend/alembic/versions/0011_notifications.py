"""Транзакционные события, входящие уведомления и очередь доставки."""

import sqlalchemy as sa

from alembic import op

revision = "0011_notifications"
down_revision = "0010_documents"


def upgrade():
    op.create_table(
        "notification_events",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("event_type", sa.String(40), nullable=False),
        sa.Column("aggregate_type", sa.String(24), nullable=False),
        sa.Column("aggregate_id", sa.Uuid(), nullable=False),
        sa.Column("contract_id", sa.Uuid(), sa.ForeignKey("contracts.id", ondelete="RESTRICT"),
                  nullable=False),
        sa.Column("recipient_user_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="RESTRICT"),
                  nullable=False),
        sa.Column("idempotency_key", sa.String(80), nullable=False),
        sa.Column("template_version", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(),
                  nullable=False),
        sa.UniqueConstraint("event_type", "idempotency_key", "recipient_user_id"),
    )
    op.create_index(
        "ix_notification_events_recipient_order", "notification_events",
        ["recipient_user_id", sa.text("created_at DESC"), sa.text("id DESC")],
    )
    op.create_table(
        "user_notifications",
        sa.Column("id", sa.Uuid(), sa.ForeignKey("notification_events.id", ondelete="RESTRICT"),
                  primary_key=True),
        sa.Column("read_at", sa.DateTime(timezone=True)),
    )
    op.create_table(
        "notification_deliveries",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("event_id", sa.Uuid(),
                  sa.ForeignKey("notification_events.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("channel", sa.String(16), nullable=False),
        sa.Column("status", sa.String(16), nullable=False),
        sa.Column("attempt_count", sa.Integer(), nullable=False),
        sa.Column("next_attempt_at", sa.DateTime(timezone=True)),
        sa.Column("lease_until", sa.DateTime(timezone=True)),
        sa.Column("claim_token", sa.Uuid()),
        sa.Column("last_error_code", sa.String(40)),
        sa.Column("provider_message_id", sa.String(128)),
        sa.UniqueConstraint("event_id", "channel"),
        sa.CheckConstraint("channel = 'STUB'", name="channel"),
        sa.CheckConstraint("attempt_count >= 0", name="attempt_count"),
        sa.CheckConstraint(
            "status IN ('PENDING', 'PROCESSING', 'RETRY_WAIT', 'FAILED', 'CANCELLED', 'SIMULATED')",
            name="status",
        ),
        sa.CheckConstraint(
            "(status = 'PROCESSING') = (claim_token IS NOT NULL) AND "
            "(status = 'PROCESSING') = (lease_until IS NOT NULL) AND "
            "(status IN ('PENDING', 'RETRY_WAIT')) = (next_attempt_at IS NOT NULL)",
            name="claim_state",
        ),
    )
    op.create_index("ix_notification_deliveries_due", "notification_deliveries",
                    ["next_attempt_at"])
    op.create_index("ix_notification_deliveries_lease", "notification_deliveries", ["lease_until"])


def downgrade():
    op.drop_table("notification_deliveries")
    op.drop_table("user_notifications")
    op.drop_table("notification_events")
