"""Выборки согласования без управления транзакциями."""

from collections import defaultdict
from dataclasses import dataclass
from uuid import UUID

from sqlalchemy import and_, func, or_, select, true
from sqlalchemy.orm import Session, aliased

from app.core.exceptions import NotFoundError, PermissionDeniedError
from app.modules.acts.guards import active_signature_query
from app.modules.contracts.enums import ContractRole, ContractStatus
from app.modules.contracts.models import Contract, ContractParticipant
from app.modules.contracts.permissions import ContractPermission, get_allowed_actions_for_state
from app.modules.inventory.enums import InventoryStatus
from app.modules.inventory.models import Inventory, InventoryItem, InventoryRoom
from app.modules.inventory.schemas import MAX_SORT_ORDER
from app.modules.media.enums import PhotoSource, UploadState
from app.modules.media.models import MediaFile, MediaUpload
from app.modules.reviews.enums import ReviewOrigin, ReviewStatus, RoundState
from app.modules.reviews.models import InventoryReview, ItemReview, ReviewEvidence
from app.modules.users.models import User

Permission = ContractPermission
REVIEW_ACTIONS = frozenset({
    Permission.SUBMIT_INVENTORY_FOR_REVIEW, Permission.RETURN_INVENTORY_TO_DRAFT,
    Permission.CONFIRM_REVIEW_ITEM, Permission.CONFIRM_REVIEW_ROOM,
    Permission.DISPUTE_REVIEW_ITEM, Permission.ADD_REVIEW_ITEM,
    Permission.RESOLVE_REVIEW_DISPUTE,
})


@dataclass(frozen=True)
class ReviewFacts:
    has_active_owner: bool
    has_active_tenant: bool
    has_rooms: bool
    missing_room_photo: bool
    missing_condition: bool
    has_open_round: bool
    has_pending: bool
    has_disputed: bool
    can_confirm_room: bool
    can_add_item: bool
    inconsistent: bool
    has_frozen_act: bool = False

    @property
    def active_participants(self) -> bool:
        return self.has_active_owner and self.has_active_tenant

    @property
    def meets_submission_requirements(self) -> bool:
        return (
            self.active_participants and self.has_rooms
            and not self.missing_room_photo and not self.missing_condition
        )


def _active_role(role: ContractRole, contract_id):
    return (
        select(ContractParticipant.id).join(User, User.id == ContractParticipant.user_id)
        .where(ContractParticipant.contract_id == contract_id,
               ContractParticipant.role == role, User.deactivated_at.is_(None))
    )


def rooms_without_camera_photo(inventory_id):
    active_camera = (
        select(MediaFile.id).join(MediaUpload, MediaUpload.media_id == MediaFile.id)
        .where(MediaFile.inventory_room_id == InventoryRoom.id,
               MediaFile.source == PhotoSource.CAMERA, MediaUpload.state == UploadState.READY)
        .correlate(InventoryRoom).exists()
    )
    return select(InventoryRoom.id).where(
        InventoryRoom.inventory_id == inventory_id, ~active_camera,
    )


def items_without_condition(inventory_id):
    return select(InventoryItem.id).where(
        InventoryItem.inventory_id == inventory_id, InventoryItem.condition.is_(None),
    )


def _open_positions(inventory_id):
    return (
        select(ItemReview.id).join(InventoryReview, ItemReview.review_id == InventoryReview.id)
        .where(InventoryReview.inventory_id == inventory_id,
               InventoryReview.state == RoundState.OPEN)
    )


def requires_evidence():
    return or_(
        ItemReview.origin == ReviewOrigin.TENANT_ADDITION,
        ItemReview.tenant_comment.is_not(None),
    )


def ready_evidence_join():
    return and_(
        MediaUpload.media_id == ReviewEvidence.id,
        MediaUpload.storage_key == ReviewEvidence.storage_key,
        MediaUpload.state == UploadState.READY,
    )


def fact_columns():
    """Одинаковые предикаты для согласования и проекции договора."""
    inventory_id = Inventory.id
    belongs = InventoryRoom.inventory_id == inventory_id
    open_round = select(InventoryReview.id).where(
        InventoryReview.inventory_id == inventory_id, InventoryReview.state == RoundState.OPEN,
    )
    positions = _open_positions(inventory_id)
    pending = positions.where(ItemReview.status == ReviewStatus.PENDING)
    disputed = positions.where(ItemReview.status == ReviewStatus.DISPUTED)
    position_for_item = positions.where(
        ItemReview.item_id == InventoryItem.id, ItemReview.room_id == InventoryItem.room_id,
    ).correlate(Inventory, InventoryItem)
    live_item = select(InventoryItem.id).where(
        InventoryItem.id == ItemReview.item_id, InventoryItem.inventory_id == inventory_id,
        InventoryItem.room_id == ItemReview.room_id,
    ).correlate(Inventory, ItemReview)
    missing_positions = select(InventoryItem.id).where(
        InventoryItem.inventory_id == inventory_id, ~position_for_item.exists(),
    ).correlate(Inventory)
    orphan_positions = positions.where(~live_item.exists()).correlate(Inventory)
    missing_evidence = (
        positions.outerjoin(ReviewEvidence, ReviewEvidence.item_review_id == ItemReview.id)
        .outerjoin(MediaUpload, ready_evidence_join())
        .where(requires_evidence(), MediaUpload.id.is_(None)).correlate(Inventory)
    )
    room_pending = pending.where(ItemReview.room_id == InventoryRoom.id)
    room_disputed = disputed.where(ItemReview.room_id == InventoryRoom.id)
    confirmable = select(InventoryRoom.id).where(
        belongs,
        room_pending.correlate(Inventory, InventoryRoom).exists(),
        ~room_disputed.correlate(Inventory, InventoryRoom).exists(),
    )
    maxed = select(InventoryItem.id).where(
        InventoryItem.room_id == InventoryRoom.id, InventoryItem.sort_order == MAX_SORT_ORDER,
    ).correlate(InventoryRoom)
    addable = select(InventoryRoom.id).where(belongs, ~maxed.exists())
    return (
        _active_role(ContractRole.OWNER, Inventory.contract_id).correlate(Inventory).exists(),
        _active_role(ContractRole.TENANT, Inventory.contract_id).correlate(Inventory).exists(),
        select(InventoryRoom.id).where(belongs).correlate(Inventory).exists(),
        rooms_without_camera_photo(inventory_id).correlate(Inventory).exists(),
        items_without_condition(inventory_id).correlate(Inventory).exists(),
        open_round.correlate(Inventory).exists(),
        pending.correlate(Inventory).exists(),
        disputed.correlate(Inventory).exists(),
        confirmable.correlate(Inventory).exists(),
        addable.correlate(Inventory).exists(),
        or_(missing_positions.exists(), orphan_positions.exists(), missing_evidence.exists()),
        active_signature_query(Inventory.contract_id).correlate(Inventory).exists(),
    )


def get_review_facts(db: Session, inventory_id: UUID) -> ReviewFacts:
    row = db.execute(
        select(*fact_columns()).select_from(Inventory).where(Inventory.id == inventory_id),
    ).one()
    return ReviewFacts(*row)


def allowed_actions(
    role: ContractRole, lifecycle: ContractStatus, status: InventoryStatus, facts: ReviewFacts,
) -> list[Permission]:
    if facts.has_frozen_act:
        return []
    allowed = get_allowed_actions_for_state(role, lifecycle, status)
    valid_round = facts.active_participants and facts.has_open_round and not facts.inconsistent
    eligible = {
        Permission.SUBMIT_INVENTORY_FOR_REVIEW:
            facts.meets_submission_requirements and not facts.has_open_round,
        Permission.RETURN_INVENTORY_TO_DRAFT: facts.active_participants and facts.has_open_round,
        Permission.CONFIRM_REVIEW_ITEM: valid_round and facts.has_pending,
        Permission.DISPUTE_REVIEW_ITEM: valid_round and facts.has_pending,
        Permission.CONFIRM_REVIEW_ROOM: valid_round and facts.can_confirm_room,
        Permission.ADD_REVIEW_ITEM: valid_round and facts.can_add_item,
        Permission.RESOLVE_REVIEW_DISPUTE: valid_round and facts.has_disputed,
    }
    return [action for action in allowed if action in eligible and eligible[action]]


def inventory_access(actor_id: UUID):
    membership = aliased(ContractParticipant)
    return (
        select(Inventory, Contract.lifecycle_status, membership.role)
        .join(Contract, Contract.id == Inventory.contract_id)
        .join(membership, membership.contract_id == Contract.id)
        .join(User, User.id == membership.user_id)
        .where(membership.user_id == actor_id, User.deactivated_at.is_(None))
        .execution_options(populate_existing=True)
    )


def require_access(role: ContractRole, lifecycle: ContractStatus, status: InventoryStatus) -> None:
    if Permission.READ_INVENTORY not in get_allowed_actions_for_state(role, lifecycle, status):
        raise PermissionDeniedError("Опись недоступна для просмотра")


def current_review(db: Session, contract_id: UUID, actor_id: UUID):
    facts = fact_columns()
    access = inventory_access(actor_id)
    base = access.where(Inventory.contract_id == contract_id).with_only_columns(
        Inventory.id.label("inventory_id"), Inventory.status, Inventory.revision,
        Contract.lifecycle_status, access.selected_columns.role, *facts,
        select(func.array_agg(InventoryRoom.id)).where(
            InventoryRoom.id.in_(rooms_without_camera_photo(Inventory.id).correlate(Inventory)),
            InventoryRoom.inventory_id == Inventory.id,
        ).correlate(Inventory).scalar_subquery().label("photo_blockers"),
        select(func.array_agg(InventoryItem.id)).where(
            InventoryItem.inventory_id == Inventory.id, InventoryItem.condition.is_(None),
        ).correlate(Inventory).scalar_subquery().label("condition_blockers"),
    )
    # Вычисляем признаки один раз до соединения списка позиций.
    snapshot = base.cte("review_snapshot").prefix_with("MATERIALIZED", dialect="postgresql")
    rows = db.execute(
        select(
            snapshot, InventoryReview, ItemReview, ReviewEvidence,
        ).select_from(snapshot).outerjoin(
            InventoryReview, and_(InventoryReview.inventory_id == snapshot.c.inventory_id,
                                  InventoryReview.state == RoundState.OPEN),
        ).outerjoin(ItemReview, ItemReview.review_id == InventoryReview.id)
        .outerjoin(ReviewEvidence, ReviewEvidence.item_review_id == ItemReview.id)
        .execution_options(populate_existing=True),
    ).all()
    if not rows:
        raise NotFoundError()
    inventory_id, status, revision, lifecycle, role, *rest = rows[0]
    require_access(role, lifecycle, status)
    facts = ReviewFacts(*rest[:-5])
    return (
        inventory_id, status, revision, lifecycle, role, facts, rest[-3],
        [(row[-2], row[-1]) for row in rows if row[-2] is not None],
        rest[-5] or [], rest[-4] or [],
    )


def round_rows(db: Session, contract_id: UUID, actor_id: UUID, review_id: UUID):
    rows = db.execute(
        inventory_access(actor_id).where(Inventory.contract_id == contract_id)
        .join(InventoryReview, InventoryReview.inventory_id == Inventory.id)
        .where(InventoryReview.id == review_id)
        .outerjoin(ItemReview, ItemReview.review_id == InventoryReview.id)
        .outerjoin(ReviewEvidence, ReviewEvidence.item_review_id == ItemReview.id)
        .add_columns(InventoryReview, ItemReview, ReviewEvidence),
    ).all()
    if not rows:
        raise NotFoundError()
    inventory, lifecycle, role, review = rows[0][:4]
    require_access(role, lifecycle, inventory.status)
    return review, [(row[4], row[5]) for row in rows if row[4] is not None]


def list_rounds(db: Session, contract_id: UUID, actor_id: UUID, limit: int, offset: int):
    page = (
        select(InventoryReview).where(InventoryReview.inventory_id == Inventory.id)
        .order_by(InventoryReview.round_number, InventoryReview.id)
        .limit(limit).offset(offset).correlate(Inventory).lateral()
    )
    count = select(func.count(InventoryReview.id)).where(
        InventoryReview.inventory_id == Inventory.id,
    ).correlate(Inventory).scalar_subquery()
    rows = db.execute(
        inventory_access(actor_id).where(Inventory.contract_id == contract_id)
        .outerjoin(page, true()).add_columns(aliased(InventoryReview, page), count)
        .order_by(page.c.round_number, page.c.id),
    ).all()
    if not rows:
        raise NotFoundError()
    inventory, lifecycle, role, _, total = rows[0]
    require_access(role, lifecycle, inventory.status)
    return [row[3] for row in rows if row[3] is not None], total


def evidence_for_reader(db: Session, actor_id: UUID, media_id: UUID) -> ReviewEvidence:
    row = db.execute(
        inventory_access(actor_id)
        .join(InventoryReview, InventoryReview.inventory_id == Inventory.id)
        .join(ReviewEvidence, ReviewEvidence.review_id == InventoryReview.id)
        .where(ReviewEvidence.id == media_id).add_columns(ReviewEvidence),
    ).one_or_none()
    if row is None:
        raise NotFoundError()
    require_access(row[2], row[1], row[0].status)
    return row[3]


def submission_rows(db: Session, inventory_id: UUID):
    rooms = list(db.scalars(
        select(InventoryRoom).where(InventoryRoom.inventory_id == inventory_id)
        .order_by(InventoryRoom.id).with_for_update(of=InventoryRoom)
        .execution_options(populate_existing=True),
    ))
    items = list(db.scalars(
        select(InventoryItem).where(InventoryItem.inventory_id == inventory_id)
        .order_by(InventoryItem.id).with_for_update(of=InventoryItem)
        .execution_options(populate_existing=True),
    ))
    photos = db.scalars(
        select(MediaFile).join(MediaUpload, MediaUpload.media_id == MediaFile.id)
        .where(
            or_(MediaFile.inventory_room_id.in_([row.id for row in rooms]),
                MediaFile.inventory_item_id.in_([row.id for row in items])),
            MediaUpload.state == UploadState.READY,
        ).order_by(MediaFile.received_at, MediaFile.id),
    )
    by_target = defaultdict(list)
    for photo in photos:
        by_target[photo.inventory_room_id or photo.inventory_item_id].append({
            "id": str(photo.id), "content_type": photo.content_type, "sha256": photo.sha256,
            "source": photo.source.value, "received_at": photo.received_at.isoformat(),
        })
    return rooms, items, by_target
