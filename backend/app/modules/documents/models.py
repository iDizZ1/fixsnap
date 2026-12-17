import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB

from app.db.base import Base
from app.db.mixins import TimestampMixin, UUIDMixin


class ActDocument(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "act_documents"
    __table_args__ = (
        sa.UniqueConstraint("act_revision_id", "template_version", "locale"),
        sa.ForeignKeyConstraint(
            ["id", "final_attempt_id"],
            ["document_storage_attempts.document_id", "document_storage_attempts.id"],
            name="fk_document_final", use_alter=True, ondelete="RESTRICT",
        ),
        sa.CheckConstraint(
            "locale = 'ru-RU'", name="locale",
        ),
        sa.CheckConstraint(
            "jsonb_typeof(render_manifest) = 'object'", name="manifest",
        ),
        sa.CheckConstraint(
            "state IN ('QUEUED','PROCESSING','RETRY_WAIT','READY','FAILED')", name="state",
        ),
        sa.CheckConstraint(
            "(state='PROCESSING')=(claim_token IS NOT NULL)", name="claim",
        ),
        sa.CheckConstraint(
            "(state='PROCESSING')=(lease_until IS NOT NULL)", name="lease",
        ),
        sa.CheckConstraint(
            "(state IN ('QUEUED','RETRY_WAIT'))=(available_at IS NOT NULL)", name="due",
        ),
        sa.CheckConstraint(
            "(state='READY')=(final_attempt_id IS NOT NULL)", name="final",
        ),
        sa.CheckConstraint(
            "(state='READY')=(ready_at IS NOT NULL)", name="ready",
        ),
        sa.CheckConstraint(
            "(state='FAILED')=(failed_at IS NOT NULL)", name="failed",
        ),
        sa.CheckConstraint(
            "template_fingerprint ~ '^[0-9a-f]{64}$'", name="template_fingerprint",
        ),
        sa.CheckConstraint(
            "source_snapshot_sha256 ~ '^[0-9a-f]{64}$'", name="source_snapshot_sha256",
        ),
        sa.CheckConstraint(
            "render_manifest_sha256 ~ '^[0-9a-f]{64}$'", name="render_manifest_sha256",
        ),
        sa.CheckConstraint(
            "generation_attempts>=0", name="generation_attempts",
        ),
        sa.CheckConstraint(
            "reconcile_attempts>=0", name="reconcile_attempts",
        ),
        sa.CheckConstraint(
            "retry_cycle>=0", name="retry_cycle",
        ),
        sa.CheckConstraint(
            "generation_cycle_attempts>=0", name="generation_cycle_attempts",
        ),
        sa.CheckConstraint(
            "reconcile_cycle_attempts>=0", name="reconcile_cycle_attempts",
        ),
        sa.Index(
            "ix_doc_revision", "act_revision_id",
        ),
        sa.Index(
            "ix_doc_due", "available_at", "id",
            postgresql_where=sa.text("state IN ('QUEUED','RETRY_WAIT')"),
        ),
        sa.Index(
            "ix_doc_expiry", "lease_until",
            postgresql_where=sa.text("state='PROCESSING'"),
        ),
    )

    act_revision_id = sa.Column(
        sa.Uuid(), sa.ForeignKey("act_revisions.id", ondelete="RESTRICT"), nullable=False,
    )
    template_version = sa.Column(
        sa.String(64), nullable=False,
    )
    template_fingerprint = sa.Column(
        sa.String(64), nullable=False,
    )
    locale = sa.Column(
        sa.String(16), nullable=False,
    )
    source_snapshot_sha256 = sa.Column(
        sa.String(64), nullable=False,
    )
    render_manifest = sa.Column(
        JSONB, nullable=False,
    )
    render_manifest_sha256 = sa.Column(
        sa.String(64), nullable=False,
    )
    state = sa.Column(
        sa.String(64), nullable=False,
    )
    final_attempt_id = sa.Column(
        sa.Uuid(),
    )
    available_at = sa.Column(
        sa.DateTime(timezone=True),
    )
    claim_token = sa.Column(
        sa.Uuid(),
    )
    lease_until = sa.Column(
        sa.DateTime(timezone=True),
    )
    generation_attempts = sa.Column(
        sa.Integer(), server_default=sa.text("0"), nullable=False,
    )
    reconcile_attempts = sa.Column(
        sa.Integer(), server_default=sa.text("0"), nullable=False,
    )
    retry_cycle = sa.Column(
        sa.Integer(), server_default=sa.text("0"), nullable=False,
    )
    generation_cycle_attempts = sa.Column(
        sa.Integer(), server_default=sa.text("0"), nullable=False,
    )
    reconcile_cycle_attempts = sa.Column(
        sa.Integer(), server_default=sa.text("0"), nullable=False,
    )
    last_error_code = sa.Column(
        sa.String(64),
    )
    ready_at = sa.Column(
        sa.DateTime(timezone=True),
    )
    failed_at = sa.Column(
        sa.DateTime(timezone=True),
    )


class DocumentStorageAttempt(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "document_storage_attempts"
    __table_args__ = (
        sa.UniqueConstraint("document_id", "id"),
        sa.UniqueConstraint("storage_key"),
        sa.CheckConstraint(
            "state IN ('CANDIDATE','REFERENCED','ABANDONED','DELETED','BLOCKED')", name="state",
        ),
        sa.CheckConstraint(
            "write_outcome IN ('UNCONFIRMED','CONFIRMED','UNKNOWN','REJECTED','KEY_CONFLICT')",
            name="outcome",
        ),
        sa.CheckConstraint(
            "content_type='application/pdf' AND page_count>0 AND expected_size_bytes>0", name="pdf",
        ),
        sa.CheckConstraint(
            "(write_outcome='CONFIRMED')=(confirmed_at IS NOT NULL)", name="confirmed",
        ),
        sa.CheckConstraint(
            "state!='REFERENCED' OR write_outcome='CONFIRMED'", name="published",
        ),
        sa.CheckConstraint(
            "state='ABANDONED' OR (next_cleanup_at IS NULL AND cleanup_claim_token IS NULL)",
            name="cleanup",
        ),
        sa.CheckConstraint(
            "(cleanup_claim_token IS NULL)=(cleanup_lease_until IS NULL)", name="lease",
        ),
        sa.CheckConstraint(
            "(state='DELETED')=(deleted_at IS NOT NULL)", name="deleted",
        ),
        sa.CheckConstraint(
            "expected_sha256 ~ '^[0-9a-f]{64}$'", name="expected_sha256",
        ),
        sa.CheckConstraint(
            "cleanup_attempts>=0", name="cleanup_attempts",
        ),
        sa.Index(
            "uq_doc_live", "document_id", unique=True,
            postgresql_where=sa.text("state IN ('CANDIDATE','REFERENCED')"),
        ),
        sa.Index(
            "ix_doc_cleanup", "next_cleanup_at",
            postgresql_where=sa.text("state='ABANDONED'"),
        ),
    )

    document_id = sa.Column(
        sa.Uuid(), sa.ForeignKey("act_documents.id", ondelete="RESTRICT"), nullable=False,
    )
    origin_claim_token = sa.Column(
        sa.Uuid(), nullable=False,
    )
    storage_key = sa.Column(
        sa.String(200), nullable=False,
    )
    expected_sha256 = sa.Column(
        sa.String(64), nullable=False,
    )
    expected_size_bytes = sa.Column(
        sa.BigInteger(), nullable=False,
    )
    page_count = sa.Column(
        sa.Integer(), nullable=False,
    )
    content_type = sa.Column(
        sa.String(64), nullable=False,
    )
    write_outcome = sa.Column(
        sa.String(64), nullable=False,
    )
    state = sa.Column(
        sa.String(64), nullable=False,
    )
    confirmed_at = sa.Column(
        sa.DateTime(timezone=True),
    )
    next_cleanup_at = sa.Column(
        sa.DateTime(timezone=True),
    )
    cleanup_claim_token = sa.Column(
        sa.Uuid(),
    )
    cleanup_lease_until = sa.Column(
        sa.DateTime(timezone=True),
    )
    cleanup_attempts = sa.Column(
        sa.Integer(), server_default=sa.text("0"), nullable=False,
    )
    last_error_code = sa.Column(
        sa.String(64),
    )
    deleted_at = sa.Column(
        sa.DateTime(timezone=True),
    )
