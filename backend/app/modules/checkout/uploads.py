"""Фотографии выезда в общем журнале загрузок."""

from dataclasses import dataclass
from uuid import UUID

from app.core.exceptions import BusinessValidationError
from app.modules.acts.security import snapshot_digest
from app.modules.checkout import schemas
from app.modules.checkout.config import settings
from app.modules.checkout.models import CheckoutPhoto
from app.modules.checkout.state import load, lookup, require
from app.modules.inspections.baseline import require as integrity
from app.modules.media.enums import TargetKind
from app.modules.media.exceptions import MediaQuotaError
from app.modules.media.repository import Target, get_attempt
from app.modules.media.schemas import PhotoMetadata


def photo_data(photo):
    return dict(
        **PhotoMetadata.model_validate(photo).model_dump(mode="json"),
        kind="EVIDENCE" if photo.finding_id else "CAPTURE",
        sealed_at=photo.sealed_at, superseded_at=photo.superseded_at,
        content_path=f"/api/v1/checkout-media/{photo.id}/content",
        capture_generation=photo.capture_generation, capture_kind=photo.capture_kind,
        capture_note=photo.capture_note, finding_id=photo.finding_id, task_id=photo.task_id,
    )


def resolve(db, actor, contract, task_id, finding_id):
    try:
        state = load(db, actor, contract)
        if finding_id:
            task_id = lookup(state.findings, finding_id).task_id
        task = lookup(state.tasks, task_id)
        kind = TargetKind.ITEM if task.item_id else TargetKind.ROOM
        target = Target(contract, kind, task.item_id or task.room_id)
        return target, state.obj.id, task.id, task.capture_generation
    finally:
        db.rollback()


@dataclass
class Upload:
    actor_id: UUID
    target: Target
    checkout_id: UUID
    task_id: UUID
    generation: int
    finding_id: UUID | None
    fields: schemas.Evidence

    @property
    def client_id(self):
        return self.fields.client_upload_id

    def reservation_fields(self):
        return dict(context="CHECK_EVIDENCE" if self.finding_id else "CHECK_CAPTURE",
                    checkout_id=self.checkout_id, checkout_task_id=self.task_id,
                    checkout_finding_id=self.finding_id, capture_generation=self.generation)

    def matches_target(self, entry):
        return (entry.contract_id == self.target.contract_id
                and entry.target_kind == self.target.kind and entry.target_id == self.target.id
                and all(getattr(entry, k) == v for k, v in self.reservation_fields().items()))

    def read_attempt(self, db):
        state = load(db, self.actor_id, self.target.contract_id)
        lookup(state.tasks, self.task_id)
        if self.finding_id:
            lookup(state.findings, self.finding_id)
        entry = get_attempt(db, self.actor_id, self.client_id)
        if entry and entry.checkout_task_id == self.task_id:
            self.generation = entry.capture_generation
        return entry, state.photos.get(entry.media_id) if entry else None

    def require_new(self, db):
        state = load(db, self.actor_id, self.target.contract_id)
        require(state.lifecycle == "CHECKOUT")

    def lock_inventory(self, db):
        self.state = load(db, self.actor_id, self.target.contract_id)
        return self.state.ctx.inventory

    def lock_target(self, db, inventory):
        state = self.state
        require(state.lifecycle == "CHECKOUT" and state.obj.id == self.checkout_id)
        task = lookup(state.tasks, self.task_id)
        if self.finding_id:
            finding = lookup(state.findings, self.finding_id)
            require(state.obj.status == "IN_REVIEW" and finding.task_id == task.id
                    and finding.state in ("PENDING_OWNER", "PENDING_TENANT", "DISPUTED")
                    and finding.capture_generation == task.capture_generation)
        else:
            require(state.obj.status == "CAPTURING")
            if task.kind == "NO_BASELINE" and self.fields.capture_kind != "CONTEXT":
                raise BusinessValidationError("Требуется фото окружения")
        return task

    def check_version(self, inventory, locked):
        self.state.check(self.fields.expected_version)
        require(locked.capture_generation == self.generation)

    def check_quota(self, db, inventory_id, size, media_settings):
        photos = self.state.photos.values()
        limits = settings()
        if sum(p.size_bytes for p in photos) + size > limits.max_bytes:
            raise MediaQuotaError()
        if self.finding_id:
            count = sum(p.finding_id == self.finding_id and p.uploaded_by_user_id == self.actor_id
                        for p in photos)
            if count >= limits.max_evidence_per_side_per_finding:
                raise MediaQuotaError()
        else:
            require(self.task_id not in self.state.current)
            if self.generation > limits.max_sealed_photos_per_task:
                raise MediaQuotaError()

    def fingerprint(self, digest):
        return snapshot_digest(dict(
            **self.reservation_fields(), contract_id=self.target.contract_id,
            target_kind=self.target.kind, target_id=self.target.id, sha256=digest,
            fields=self.fields.model_dump(exclude={"client_upload_id"}),
        ))

    def attach(self, db, inventory, locked, entry, data):
        photo = CheckoutPhoto(
            **data, checkout_id=self.checkout_id, task_id=self.task_id,
            capture_generation=self.generation, finding_id=self.finding_id,
            upload_context=entry.context, capture_kind=getattr(self.fields, "capture_kind", None),
            capture_note=self.fields.capture_note,
            sealed_at=data["received_at"] if self.finding_id else None,
        )
        if self.finding_id:
            locked.owner_review = locked.tenant_review = None
        db.add(photo)
        return photo

    def advance_version(self, db, inventory, locked, photo):
        self.state.record("PHOTO_ADDED", dict(task_id=str(self.task_id),
                                             generation=self.generation))
        return self.state.obj.version

    def result(self, entry, photo):
        integrity(photo and photo.sha256 == entry.expected_sha256
                  and photo.storage_key == entry.storage_key and photo.task_id == self.task_id)
        # Повтор возвращает метаданные на момент публикации, включая прежнее поколение.
        result = photo_data(photo)
        result["superseded_at"] = None
        if not self.finding_id:
            result["sealed_at"] = None
        return dict(photo=result, checkout_version=entry.result_revision)
