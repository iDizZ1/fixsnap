import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB

from app.db.base import Base


class Checkout(Base):
    __tablename__ = "checkouts"
    __table_args__ = (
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


class CheckoutTask(Base):
    __tablename__ = "checkout_tasks"
    __table_args__ = (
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


class CheckoutEvent(Base):
    __tablename__ = "checkout_events"
    __table_args__ = (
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


class CheckoutPhoto(Base):
    __tablename__ = "checkout_photos"
    __table_args__ = (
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
        sa.ForeignKeyConstraint(
            ["finding_id", "checkout_id", "task_id", "capture_generation"],
            ["checkout_findings.id", "checkout_findings.checkout_id",
             "checkout_findings.task_id", "checkout_findings.capture_generation"],
            name="fk_checkout_evidence", ondelete="RESTRICT", use_alter=True,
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
        sa.Index(
            "uq_checkout_photos_current", "task_id", unique=True,
            postgresql_where=sa.text("finding_id IS NULL AND superseded_at IS NULL"),
        ),
    )


class CheckoutFinding(Base):
    __tablename__ = "checkout_findings"
    __table_args__ = (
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
