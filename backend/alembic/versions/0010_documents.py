"""Неизменяемые документы и журнал записи PDF."""

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB

from alembic import op

revision = "0010_documents"
down_revision = "0009_checkout"


def upgrade():
    op.create_table(
        "act_documents",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False,
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False,
        ),
        sa.Column(
            "act_revision_id", sa.Uuid(), sa.ForeignKey("act_revisions.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column(
            "template_version", sa.String(64), nullable=False,
        ),
        sa.Column(
            "template_fingerprint", sa.String(64), nullable=False,
        ),
        sa.Column(
            "locale", sa.String(16), nullable=False,
        ),
        sa.Column(
            "source_snapshot_sha256", sa.String(64), nullable=False,
        ),
        sa.Column(
            "render_manifest", JSONB, nullable=False,
        ),
        sa.Column(
            "render_manifest_sha256", sa.String(64), nullable=False,
        ),
        sa.Column(
            "state", sa.String(64), nullable=False,
        ),
        sa.Column(
            "final_attempt_id", sa.Uuid(),
        ),
        sa.Column(
            "available_at", sa.DateTime(timezone=True),
        ),
        sa.Column(
            "claim_token", sa.Uuid(),
        ),
        sa.Column(
            "lease_until", sa.DateTime(timezone=True),
        ),
        sa.Column(
            "generation_attempts", sa.Integer(), server_default=sa.text("0"), nullable=False,
        ),
        sa.Column(
            "reconcile_attempts", sa.Integer(), server_default=sa.text("0"), nullable=False,
        ),
        sa.Column(
            "retry_cycle", sa.Integer(), server_default=sa.text("0"), nullable=False,
        ),
        sa.Column(
            "generation_cycle_attempts", sa.Integer(), server_default=sa.text("0"), nullable=False,
        ),
        sa.Column(
            "reconcile_cycle_attempts", sa.Integer(), server_default=sa.text("0"), nullable=False,
        ),
        sa.Column(
            "last_error_code", sa.String(64),
        ),
        sa.Column(
            "ready_at", sa.DateTime(timezone=True),
        ),
        sa.Column(
            "failed_at", sa.DateTime(timezone=True),
        ),
        sa.UniqueConstraint("act_revision_id", "template_version", "locale"),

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
    )
    op.create_index(
        "ix_doc_revision", "act_documents", ["act_revision_id"],
    )
    op.create_index(
        "ix_doc_due", "act_documents", ["available_at", "id"],
            postgresql_where=sa.text("state IN ('QUEUED','RETRY_WAIT')"),
    )
    op.create_index(
        "ix_doc_expiry", "act_documents", ["lease_until"],
            postgresql_where=sa.text("state='PROCESSING'"),
    )
    op.create_table(
        "document_storage_attempts",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False,
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False,
        ),
        sa.Column(
            "document_id", sa.Uuid(), sa.ForeignKey("act_documents.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column(
            "origin_claim_token", sa.Uuid(), nullable=False,
        ),
        sa.Column(
            "storage_key", sa.String(200), nullable=False,
        ),
        sa.Column(
            "expected_sha256", sa.String(64), nullable=False,
        ),
        sa.Column(
            "expected_size_bytes", sa.BigInteger(), nullable=False,
        ),
        sa.Column(
            "page_count", sa.Integer(), nullable=False,
        ),
        sa.Column(
            "content_type", sa.String(64), nullable=False,
        ),
        sa.Column(
            "write_outcome", sa.String(64), nullable=False,
        ),
        sa.Column(
            "state", sa.String(64), nullable=False,
        ),
        sa.Column(
            "confirmed_at", sa.DateTime(timezone=True),
        ),
        sa.Column(
            "next_cleanup_at", sa.DateTime(timezone=True),
        ),
        sa.Column(
            "cleanup_claim_token", sa.Uuid(),
        ),
        sa.Column(
            "cleanup_lease_until", sa.DateTime(timezone=True),
        ),
        sa.Column(
            "cleanup_attempts", sa.Integer(), server_default=sa.text("0"), nullable=False,
        ),
        sa.Column(
            "last_error_code", sa.String(64),
        ),
        sa.Column(
            "deleted_at", sa.DateTime(timezone=True),
        ),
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
    )
    op.create_index(
        "uq_doc_live", "document_storage_attempts", ["document_id"], unique=True,
            postgresql_where=sa.text("state IN ('CANDIDATE','REFERENCED')"),
    )
    op.create_index(
        "ix_doc_cleanup", "document_storage_attempts", ["next_cleanup_at"],
            postgresql_where=sa.text("state='ABANDONED'"),
    )
    op.create_foreign_key(
        "fk_document_final", "act_documents", "document_storage_attempts",
        ["id", "final_attempt_id"], ["document_id", "id"], ondelete="RESTRICT",
    )
    op.execute("""
        CREATE FUNCTION protect_act_documents() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
            IF OLD.state='READY' OR TG_OP='DELETE' OR
               OLD.id IS DISTINCT FROM NEW.id OR
               OLD.act_revision_id IS DISTINCT FROM NEW.act_revision_id OR
               OLD.template_version IS DISTINCT FROM NEW.template_version OR
               OLD.template_fingerprint IS DISTINCT FROM NEW.template_fingerprint OR
               OLD.locale IS DISTINCT FROM NEW.locale OR
               OLD.source_snapshot_sha256 IS DISTINCT FROM NEW.source_snapshot_sha256 OR
               OLD.render_manifest IS DISTINCT FROM NEW.render_manifest OR
               OLD.render_manifest_sha256 IS DISTINCT FROM NEW.render_manifest_sha256 OR
               OLD.created_at IS DISTINCT FROM NEW.created_at THEN
                RAISE EXCEPTION 'Изменение документа запрещено';
            END IF;
            RETURN NEW;
        END $$;
    """)
    op.execute("""
        CREATE TRIGGER protect_act_documents BEFORE UPDATE OR DELETE
        ON act_documents FOR EACH ROW EXECUTE FUNCTION protect_act_documents()
    """)
    op.execute("""
        CREATE FUNCTION protect_document_storage_attempts() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
            IF OLD.state='REFERENCED' OR TG_OP='DELETE' OR
               OLD.id IS DISTINCT FROM NEW.id OR
               OLD.document_id IS DISTINCT FROM NEW.document_id OR
               OLD.origin_claim_token IS DISTINCT FROM NEW.origin_claim_token OR
               OLD.storage_key IS DISTINCT FROM NEW.storage_key OR
               OLD.expected_sha256 IS DISTINCT FROM NEW.expected_sha256 OR
               OLD.expected_size_bytes IS DISTINCT FROM NEW.expected_size_bytes OR
               OLD.page_count IS DISTINCT FROM NEW.page_count OR
               OLD.content_type IS DISTINCT FROM NEW.content_type OR
               OLD.created_at IS DISTINCT FROM NEW.created_at THEN
                RAISE EXCEPTION 'Изменение документа запрещено';
            END IF;
            RETURN NEW;
        END $$;
    """)
    op.execute("""
        CREATE TRIGGER protect_document_storage_attempts BEFORE UPDATE OR DELETE
        ON document_storage_attempts FOR EACH ROW
        EXECUTE FUNCTION protect_document_storage_attempts()
    """)


def downgrade():
    op.execute("""
        DO $$ BEGIN
            IF EXISTS (SELECT FROM act_documents)
                OR EXISTS (SELECT FROM document_storage_attempts) THEN
                RAISE EXCEPTION 'Откат уничтожит документы';
            END IF;
        END $$;
    """)
    op.drop_constraint("fk_document_final", "act_documents", type_="foreignkey")
    op.drop_table("document_storage_attempts")
    op.drop_table("act_documents")
    op.execute("DROP FUNCTION protect_document_storage_attempts()")
    op.execute("DROP FUNCTION protect_act_documents()")
