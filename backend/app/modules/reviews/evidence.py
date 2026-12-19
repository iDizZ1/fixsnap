"""Адаптация общего протокола Media к спору и добавлению предмета."""

from dataclasses import dataclass
from hashlib import sha256
from json import dumps
from uuid import UUID, uuid4

from sqlalchemy import and_, func, select
from sqlalchemy.orm import Session

from app.core.exceptions import InvalidStateError, NotFoundError, ServiceUnavailableError
from app.modules.contracts.enums import ContractRole
from app.modules.contracts.permissions import require_contract_permission
from app.modules.inventory import revisions
from app.modules.inventory.enums import InventoryStatus, ItemCondition
from app.modules.inventory.models import Inventory, InventoryItem, InventoryRoom
from app.modules.inventory.schemas import MAX_SORT_ORDER
from app.modules.media.config import MediaSettings
from app.modules.media.enums import TargetKind, UploadContext
from app.modules.media.exceptions import MediaQuotaError
from app.modules.media.models import MediaUpload
from app.modules.media.repository import Target
from app.modules.notifications import events as notifications
from app.modules.reviews import repository, service
from app.modules.reviews.enums import ReviewOrigin, ReviewStatus, RoundState
from app.modules.reviews.exceptions import RoundConflictError
from app.modules.reviews.models import InventoryReview, ItemReview, ReviewEvidence
from app.modules.reviews.repository import Permission
from app.modules.reviews.schemas import (
    AdditionFields,
    DisputeFields,
    EvidenceDetails,
    EvidenceResult,
)


@dataclass(frozen=True, slots=True)
class ReviewUpload:
    actor_id: UUID
    target: Target
    fields: DisputeFields | AdditionFields

    @property
    def client_id(self) -> UUID:
        return self.fields.client_upload_id

    @property
    def is_addition(self) -> bool:
        return self.target.kind == TargetKind.ROOM

    @property
    def context(self) -> UploadContext:
        return UploadContext.REVIEW_ADDITION if self.is_addition else UploadContext.REVIEW_DISPUTE

    @property
    def permission(self) -> Permission:
        return Permission.ADD_REVIEW_ITEM if self.is_addition else Permission.DISPUTE_REVIEW_ITEM

    def matches_target(self, entry: MediaUpload) -> bool:
        return (
            entry.contract_id == self.target.contract_id and entry.target_kind == self.target.kind
            and entry.target_id == self.target.id and entry.context == self.context
            and entry.review_id == self.fields.review_id
        )

    def read_attempt(self, db: Session) -> tuple[MediaUpload | None, ReviewEvidence | None]:
        row = db.execute(
            repository.inventory_access(self.actor_id)
            .where(Inventory.contract_id == self.target.contract_id)
            .join(InventoryReview, and_(
                InventoryReview.inventory_id == Inventory.id,
                InventoryReview.id == self.fields.review_id,
            )).outerjoin(MediaUpload, and_(
                MediaUpload.actor_id == self.actor_id,
                MediaUpload.client_upload_id == self.client_id,
            )).outerjoin(ReviewEvidence, and_(
                ReviewEvidence.id == MediaUpload.media_id,
                ReviewEvidence.review_id == InventoryReview.id,
            )).add_columns(InventoryReview, MediaUpload, ReviewEvidence),
        ).one_or_none()
        if row is None:
            raise NotFoundError()
        inventory, lifecycle, role, review, entry, photo = row
        if entry is not None or inventory.status != InventoryStatus.DRAFT:
            repository.require_access(role, lifecycle, inventory.status)
        if entry is not None and self.matches_target(entry):
            return entry, photo
        if inventory.status == InventoryStatus.DRAFT:
            return entry, photo
        if self.is_addition:
            historical = any(s["room_id"] == str(self.target.id) for s in review.rooms_snapshot)
        else:
            historical = db.scalar(select(ItemReview.id).where(
                ItemReview.review_id == review.id, ItemReview.item_id == self.target.id,
            )) is not None
        model = InventoryRoom if self.is_addition else InventoryItem
        if not historical and db.scalar(select(model.id).where(
            model.id == self.target.id, model.inventory_id == inventory.id,
        )) is None:
            raise NotFoundError()
        return entry, photo

    def require_new(self, db: Session) -> None:
        require_contract_permission(db, self.target.contract_id, self.actor_id, self.permission)
        inventory = db.scalar(
            select(Inventory).where(Inventory.contract_id == self.target.contract_id),
        )
        review = service.locate_round(db, inventory.id, self.fields.review_id)
        revisions.check_inventory_revision(inventory, self.fields.expected_revision)
        if review.state != RoundState.OPEN:
            raise RoundConflictError()
        model = InventoryRoom if self.is_addition else InventoryItem
        target = db.scalar(select(model).where(
            model.id == self.target.id, model.inventory_id == inventory.id,
        ))
        if target is None:
            raise NotFoundError()
        if not self.is_addition:
            position = service.item_position(db, review, target, lock=False)
            service.require_status(position, ReviewStatus.PENDING)

    def lock_inventory(self, db: Session) -> Inventory:
        return service.lock_review_inventory(
            db, self.target.contract_id, self.actor_id, self.permission,
        )

    def lock_target(
        self, db: Session, inventory: Inventory,
    ) -> tuple[InventoryReview, InventoryRoom | ItemReview, int | None]:
        review = service.locate_round(db, inventory.id, self.fields.review_id, lock=True)
        revisions.check_inventory_revision(inventory, self.fields.expected_revision)
        if review.state != RoundState.OPEN:
            raise RoundConflictError()
        facts = service.get_review_progress(db, inventory.id)
        if not facts.active_participants:
            raise InvalidStateError("Оба участника договора должны быть активны")
        if facts.inconsistent:
            raise ServiceUnavailableError()
        if self.is_addition:
            room = service.lock_target(db, InventoryRoom, inventory.id, self.target.id)
            last = db.scalar(
                select(func.max(InventoryItem.sort_order)).where(InventoryItem.room_id == room.id),
            )
            if last == MAX_SORT_ORDER:
                raise InvalidStateError("Достигнут предел порядка предметов в комнате")
            return review, room, last + 1 if last is not None else 0
        item = service.lock_target(db, InventoryItem, inventory.id, self.target.id)
        position = service.item_position(db, review, item, lock=True)
        service.require_status(position, ReviewStatus.PENDING)
        return review, position, None

    def check_quota(
        self, db: Session, inventory_id: UUID, size: int, settings: MediaSettings,
    ) -> None:
        used = db.scalar(
            select(func.coalesce(func.sum(ReviewEvidence.size_bytes), 0))
            .join(InventoryReview, InventoryReview.id == ReviewEvidence.review_id)
            .where(InventoryReview.inventory_id == inventory_id),
        )
        if used + size > settings.review_evidence_max_bytes:
            raise MediaQuotaError()

    def fingerprint(self, digest: str) -> str:
        values = self.fields.model_dump(mode="json", include={
            "review_id", "expected_revision", "source", "captured_at", "angle_key", "latitude",
            "longitude", "comment",
        })
        values.update(
            contract_id=str(self.target.contract_id), target_kind=self.target.kind,
            target_id=str(self.target.id), context=self.context, sha256=digest,
            changes=self.fields.changes(),
        )
        return sha256(dumps(values, sort_keys=True, separators=(",", ":")).encode()).hexdigest()

    def reservation_fields(self) -> dict:
        return {
            "context": self.context, "review_id": self.fields.review_id,
            "reserved_item_id": uuid4() if self.is_addition else None,
        }

    def attach(
        self, db: Session, inventory: Inventory,
        locked: tuple[InventoryReview, InventoryRoom | ItemReview, int | None],
        entry: MediaUpload, data: dict,
    ) -> ReviewEvidence:
        review, target, sort_order = locked
        changes = self.fields.changes()
        if isinstance(target, InventoryRoom):
            snapshot = next(
                (s for s in review.rooms_snapshot if s["room_id"] == str(target.id)), None,
            )
            if snapshot is None or not isinstance(self.fields, AdditionFields):
                raise ServiceUnavailableError()
            db.add(InventoryItem(
                id=entry.reserved_item_id, inventory_id=inventory.id, room_id=target.id,
                name=self.fields.name, condition=ItemCondition(self.fields.condition),
                category=self.fields.category, description=self.fields.description,
                created_by_user_id=self.actor_id, sort_order=sort_order,
            ))
            position = ItemReview(
                id=uuid4(), review_id=review.id, item_id=entry.reserved_item_id, room_id=target.id,
                origin=ReviewOrigin.TENANT_ADDITION, room_snapshot=snapshot,
            )
            db.add(position)
            changes = {**changes, "sort_order": sort_order,
                       "created_by_user_id": str(self.actor_id)}
        else:
            position = target
        position.status = ReviewStatus.DISPUTED
        position.tenant_user_id = self.actor_id
        position.tenant_decided_at = data["received_at"]
        position.tenant_comment = self.fields.comment
        position.proposed_changes = changes
        db.flush()
        photo = ReviewEvidence(
            item_review_id=position.id, review_id=review.id, context=self.context, **data,
        )
        db.add(photo)
        notifications.publish(
            db, notifications.EventType.REVIEW_RESPONSE_REQUIRED, self.target.contract_id,
            review.id, role=ContractRole.OWNER, actor_id=self.actor_id, key=str(position.id),
        )
        return photo

    def result(self, entry: MediaUpload, photo: ReviewEvidence | None) -> EvidenceResult:
        if photo is None:
            raise ServiceUnavailableError()
        return EvidenceResult(
            review_id=entry.review_id, inventory_revision=entry.result_revision,
            item_id=entry.reserved_item_id if self.is_addition else entry.target_id,
            item_review_id=photo.item_review_id, evidence=EvidenceDetails.model_validate(photo),
        )
