"""Состояния согласования и проекции для описи и будущего акта."""

from collections import Counter, defaultdict
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime
from uuid import UUID, uuid4

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.exceptions import InvalidStateError, NotFoundError, ServiceUnavailableError
from app.modules.acts.guards import require_review_mutable
from app.modules.contracts.enums import ContractRole, ContractStatus
from app.modules.inventory import revisions
from app.modules.inventory.enums import InventoryStatus, ItemCondition
from app.modules.inventory.models import Inventory, InventoryItem, InventoryRoom
from app.modules.inventory.schemas import MAX_SORT_ORDER
from app.modules.notifications import events as notifications
from app.modules.reviews import repository, schemas
from app.modules.reviews.enums import Resolution, ReviewOrigin, ReviewStatus, RoundState
from app.modules.reviews.exceptions import (
    ItemAlreadyDecidedError,
    RoomHasDisputesError,
    RoundConflictError,
    SubmissionBlockedError,
)
from app.modules.reviews.models import InventoryReview, ItemReview, ReviewEvidence
from app.modules.reviews.repository import Permission, ReviewFacts


@contextmanager
def _mutation(db: Session) -> Iterator[None]:
    try:
        yield
        db.commit()
    except Exception:
        db.rollback()
        raise


def lock_review_inventory(
    db: Session, contract_id: UUID, actor_id: UUID, permission: Permission,
) -> Inventory:
    inventory = revisions.lock_inventory_for_action(db, contract_id, actor_id, permission)
    require_review_mutable(db, contract_id)
    return inventory


def get_review_progress(db: Session, inventory_id: UUID) -> ReviewFacts:
    return repository.get_review_facts(db, inventory_id)


def is_review_ready(
    progress: ReviewFacts, lifecycle: ContractStatus, inventory_status: InventoryStatus,
) -> bool:
    return (
        lifecycle == ContractStatus.DRAFT and inventory_status == InventoryStatus.IN_REVIEW
        and progress.has_open_round and progress.meets_submission_requirements
        and not (progress.has_pending or progress.has_disputed or progress.inconsistent)
    )


def _submission_blockers(
    facts: ReviewFacts, photo_rooms: list[UUID], incomplete_items: list[UUID],
) -> list[schemas.Blocker]:
    checks = (
        (facts.has_active_owner, "NO_ACTIVE_OWNER"),
        (facts.has_active_tenant, "NO_TENANT"),
        (facts.has_rooms, "NO_ROOMS"),
        (not facts.has_open_round, "REVIEW_ALREADY_OPEN"),
    )
    return [
        schemas.Blocker(code=code) for passed, code in checks if not passed
    ] + [
        schemas.Blocker(code="ROOM_CAMERA_PHOTO_REQUIRED", room_id=room)
        for room in sorted(photo_rooms)
    ] + [
        schemas.Blocker(code="ITEM_CONDITION_REQUIRED", item_id=item)
        for item in sorted(incomplete_items)
    ]


def submit(
    db: Session, actor_id: UUID, contract_id: UUID, command: schemas.InventoryCommand,
) -> schemas.RoundResult:
    with _mutation(db):
        inventory = lock_review_inventory(db, contract_id, actor_id,
                                      Permission.SUBMIT_INVENTORY_FOR_REVIEW)
        revisions.check_inventory_revision(inventory, command.expected_revision)
        facts = get_review_progress(db, inventory.id)
        if not facts.meets_submission_requirements or facts.has_open_round:
            blockers = _submission_blockers(
                facts, list(db.scalars(repository.rooms_without_camera_photo(inventory.id))),
                list(db.scalars(repository.items_without_condition(inventory.id))),
            )
            raise SubmissionBlockedError(details={
                "submission_blockers": [
                    blocker.model_dump(mode="json", exclude_none=True) for blocker in blockers
                ],
            })
        rooms, items, photos = repository.submission_rows(db, inventory.id)
        room_snapshots = {
            room.id: {"room_id": str(room.id), "name": room.name, "kind": room.kind,
                      "sort_order": room.sort_order, "photos": photos[room.id]}
            for room in sorted(rooms, key=lambda room: (room.sort_order, room.id))
        }
        latest_round = db.scalar(select(func.max(InventoryReview.round_number)).where(
            InventoryReview.inventory_id == inventory.id,
        )) or 0
        inventory.status = InventoryStatus.IN_REVIEW
        revision = revisions.bump_inventory_revision(inventory)
        review = InventoryReview(
            id=uuid4(), inventory_id=inventory.id, round_number=latest_round + 1,
            state=RoundState.OPEN, submitted_by_user_id=actor_id, submitted_revision=revision,
            submitted_at=datetime.now(UTC), rooms_snapshot=list(room_snapshots.values()),
        )
        db.add(review)
        db.flush()
        db.add_all([
            ItemReview(
                review_id=review.id, item_id=item.id, room_id=item.room_id,
                origin=ReviewOrigin.EXISTING_ITEM, status=ReviewStatus.PENDING,
                room_snapshot=room_snapshots[item.room_id],
                baseline={
                    "name": item.name, "category": item.category, "condition": item.condition.value,
                    "description": item.description, "sort_order": item.sort_order,
                    "created_by_user_id": str(item.created_by_user_id), "photos": photos[item.id],
                },
            ) for item in items
        ])
        notifications.publish(
            db, notifications.EventType.INVENTORY_SUBMITTED, contract_id, review.id,
            role=ContractRole.TENANT, actor_id=actor_id,
        )
        return _round_result(review, revision)


def _round_result(review: InventoryReview, revision: int) -> schemas.RoundResult:
    return schemas.RoundResult(
        review_id=review.id, inventory_revision=revision,
        round=schemas.RoundSummary.model_validate(review),
    )


def locate_round(
    db: Session, inventory_id: UUID, review_id: UUID, *, lock: bool = False,
) -> InventoryReview:
    statement = select(InventoryReview).where(
        InventoryReview.id == review_id, InventoryReview.inventory_id == inventory_id,
    ).execution_options(populate_existing=True)
    if lock:
        statement = statement.with_for_update(of=InventoryReview)
    review = db.scalar(statement)
    if review is None:
        raise NotFoundError()
    return review


def lock_round_action(
    db: Session, actor_id: UUID, contract_id: UUID, permission: Permission,
    review_id: UUID, expected_revision: int,
) -> tuple[Inventory, InventoryReview]:
    inventory = lock_review_inventory(db, contract_id, actor_id, permission)
    review = locate_round(db, inventory.id, review_id, lock=True)
    revisions.check_inventory_revision(inventory, expected_revision)
    if review.state != RoundState.OPEN:
        raise RoundConflictError()
    facts = get_review_progress(db, inventory.id)
    if not facts.active_participants:
        raise InvalidStateError("Оба участника договора должны быть активны")
    if facts.inconsistent and permission != Permission.RETURN_INVENTORY_TO_DRAFT:
        raise ServiceUnavailableError()
    return inventory, review


def return_to_draft(
    db: Session, actor_id: UUID, contract_id: UUID, command: schemas.ReturnCommand,
) -> schemas.RoundResult:
    with _mutation(db):
        inventory, review = lock_round_action(
            db, actor_id, contract_id, Permission.RETURN_INVENTORY_TO_DRAFT,
            command.review_id, command.expected_revision,
        )
        inventory.status = InventoryStatus.DRAFT
        review.state = RoundState.RETURNED
        review.returned_by_user_id = actor_id
        review.returned_at = datetime.now(UTC)
        review.return_reason = command.reason
        return _round_result(review, revisions.bump_inventory_revision(inventory))


def lock_target(db: Session, model, inventory_id: UUID, target_id: UUID):
    target = db.scalar(
        select(model).where(model.id == target_id, model.inventory_id == inventory_id)
        .with_for_update(of=model).execution_options(populate_existing=True),
    )
    if target is None:
        raise NotFoundError()
    return target


def item_position(
    db: Session, review: InventoryReview, item: InventoryItem, *, lock: bool,
) -> ItemReview:
    stmt = select(ItemReview).where(
        ItemReview.review_id == review.id, ItemReview.item_id == item.id,
        ItemReview.room_id == item.room_id,
    ).execution_options(populate_existing=True)
    if lock:
        stmt = stmt.with_for_update(of=ItemReview)
    position = db.scalar(stmt)
    if position is None:
        raise ServiceUnavailableError()
    return position


def require_status(position: ItemReview, status: ReviewStatus) -> None:
    if position.status != status:
        raise ItemAlreadyDecidedError()


def confirm(
    db: Session, actor_id: UUID, contract_id: UUID, item_id: UUID, command: schemas.RoundCommand,
) -> schemas.ItemResult:
    with _mutation(db):
        inventory, review = lock_round_action(
            db, actor_id, contract_id, Permission.CONFIRM_REVIEW_ITEM,
            command.review_id, command.expected_revision,
        )
        item = lock_target(db, InventoryItem, inventory.id, item_id)
        position = item_position(db, review, item, lock=True)
        require_status(position, ReviewStatus.PENDING)
        _confirm(position, actor_id, datetime.now(UTC))
        return schemas.ItemResult(
            review_id=review.id, inventory_revision=revisions.bump_inventory_revision(inventory),
            item=_item_details(position, None, []),
        )


def _confirm(position: ItemReview, actor_id: UUID, now: datetime) -> None:
    position.status = ReviewStatus.CONFIRMED
    position.tenant_user_id = actor_id
    position.tenant_decided_at = now


def confirm_room(
    db: Session, actor_id: UUID, contract_id: UUID, room_id: UUID, command: schemas.RoundCommand,
) -> schemas.RoomResult:
    with _mutation(db):
        inventory, review = lock_round_action(
            db, actor_id, contract_id, Permission.CONFIRM_REVIEW_ROOM,
            command.review_id, command.expected_revision,
        )
        lock_target(db, InventoryRoom, inventory.id, room_id)
        positions = list(db.scalars(select(ItemReview).where(
            ItemReview.review_id == review.id, ItemReview.room_id == room_id,
        ).order_by(ItemReview.id).with_for_update(of=ItemReview).execution_options(
            populate_existing=True,
        )))
        if any(position.status == ReviewStatus.DISPUTED for position in positions):
            raise RoomHasDisputesError()
        pending = [position for position in positions if position.status == ReviewStatus.PENDING]
        if not pending:
            raise InvalidStateError("В комнате нет ожидающих проверки предметов")
        now = datetime.now(UTC)
        for position in pending:
            _confirm(position, actor_id, now)
        return schemas.RoomResult(
            review_id=review.id, inventory_revision=revisions.bump_inventory_revision(inventory),
            room_id=room_id, confirmed=len(pending),
        )


def resolve(
    db: Session, actor_id: UUID, contract_id: UUID, item_id: UUID, command: schemas.ResolveCommand,
) -> schemas.ItemResult:
    with _mutation(db):
        inventory, review = lock_round_action(
            db, actor_id, contract_id, Permission.RESOLVE_REVIEW_DISPUTE,
            command.review_id, command.expected_revision,
        )
        item = lock_target(db, InventoryItem, inventory.id, item_id)
        position = item_position(db, review, item, lock=True)
        require_status(position, ReviewStatus.DISPUTED)
        evidence = db.scalar(
            select(ReviewEvidence).where(ReviewEvidence.item_review_id == position.id),
        )
        if evidence is None:
            raise ServiceUnavailableError()
        position.resolution = command.decision
        position.owner_comment = command.comment
        position.owner_user_id = actor_id
        position.resolved_at = datetime.now(UTC)
        if command.decision == Resolution.ACCEPT_CHANGE:
            if position.origin == ReviewOrigin.EXISTING_ITEM:
                changes = position.proposed_changes or {}
                if "condition" in changes:
                    item.condition = ItemCondition(changes["condition"])
                if "description" in changes:
                    item.description = changes["description"]
            position.status = ReviewStatus.CONFIRMED
        else:
            position.status = ReviewStatus.DISAGREEMENT
        return schemas.ItemResult(
            review_id=review.id, inventory_revision=revisions.bump_inventory_revision(inventory),
            item=_item_details(position, evidence, []),
        )


def _item_details(
    position: ItemReview, photo: ReviewEvidence | None, allowed: list[Permission],
) -> schemas.ItemDetails:
    actions = {
        ReviewStatus.PENDING: {Permission.CONFIRM_REVIEW_ITEM, Permission.DISPUTE_REVIEW_ITEM},
        ReviewStatus.DISPUTED: {Permission.RESOLVE_REVIEW_DISPUTE},
    }.get(position.status, set())
    tenant = None
    if position.tenant_user_id is not None:
        tenant = schemas.TenantPosition(
            user_id=position.tenant_user_id, decided_at=position.tenant_decided_at,
            comment=position.tenant_comment, proposed_changes=position.proposed_changes,
            evidence=schemas.EvidenceDetails.model_validate(photo) if photo else None,
        )
    owner = None
    if position.resolution is not None:
        owner = schemas.OwnerPosition(
            user_id=position.owner_user_id, decided_at=position.resolved_at,
            comment=position.owner_comment, decision=position.resolution,
        )
    result = position.baseline if position.status != ReviewStatus.PENDING else None
    agreed = None
    if position.origin == ReviewOrigin.TENANT_ADDITION:
        result = position.proposed_changes
    elif position.resolution == Resolution.ACCEPT_CHANGE:
        result = {**position.baseline, **(position.proposed_changes or {})}
        if not position.proposed_changes:
            agreed = position.tenant_comment
    return schemas.ItemDetails(
        item_review_id=position.id, item_id=position.item_id, room_id=position.room_id,
        review_status=position.status, origin=position.origin, baseline=position.baseline,
        room_snapshot=position.room_snapshot, tenant=tenant, owner=owner, result=result,
        agreed_comment=agreed, allowed_actions=[action for action in allowed if action in actions],
    )


def _sorted_items(rows):
    return sorted(rows, key=lambda row: (
        row[0].room_snapshot["sort_order"], row[0].room_id,
        (row[0].baseline or row[0].proposed_changes or {}).get("sort_order", 0), row[0].item_id,
    ))


def _counts(statuses: Counter) -> schemas.Counts:
    return schemas.Counts(
        total=sum(statuses.values()), pending=statuses[ReviewStatus.PENDING],
        confirmed=statuses[ReviewStatus.CONFIRMED], disputed=statuses[ReviewStatus.DISPUTED],
        disagreement=statuses[ReviewStatus.DISAGREEMENT],
        resolved=statuses[ReviewStatus.CONFIRMED] + statuses[ReviewStatus.DISAGREEMENT],
    )


def read_current(db: Session, actor_id: UUID, contract_id: UUID) -> schemas.ReviewDetails:
    (
        inv_id, status, revision, lifecycle, role, facts, review, rows, photo_rooms, conditions,
    ) = repository.current_review(db, contract_id, actor_id)
    actions = repository.allowed_actions(role, lifecycle, status, facts)
    draft = status == InventoryStatus.DRAFT
    active = review if not draft else None
    counts = defaultdict(Counter)
    addable = defaultdict(lambda: True)
    for position, _ in rows:
        counts[position.room_id][position.status] += 1
        item_data = position.baseline or position.proposed_changes or {}
        if item_data.get("sort_order") == MAX_SORT_ORDER:
            addable[position.room_id] = False
    rooms = []
    for snapshot in active.rooms_snapshot if active else []:
        room_id = UUID(snapshot["room_id"])
        progress = _counts(counts[room_id])
        eligible = {
            Permission.ADD_REVIEW_ITEM: addable[room_id],
            Permission.CONFIRM_REVIEW_ROOM: progress.pending > 0 and progress.disputed == 0,
        }
        rooms.append(schemas.RoomProgress(
            room_id=room_id, **progress.model_dump(),
            allowed_actions=[action for action in actions if eligible.get(action)],
        ))
    invalid = facts.inconsistent if active else not draft
    return schemas.ReviewDetails(
        inventory_id=inv_id, inventory_status=status, inventory_revision=revision,
        review_id=active.id if active else None,
        round_number=active.round_number if active else None,
        submitted_revision=active.submitted_revision if active else None,
        review_ready=is_review_ready(facts, lifecycle, status),
        can_submit=Permission.SUBMIT_INVENTORY_FOR_REVIEW in actions,
        submission_blockers=_submission_blockers(facts, photo_rooms, conditions) if draft else [],
        diagnostics=["REVIEW_DATA_INCONSISTENT"] if invalid else [],
        progress=_counts(Counter(position.status for position, _ in rows)) if active else None,
        rooms=rooms, items=[
            _item_details(position, photo, actions) for position, photo in _sorted_items(rows)
        ] if active else [],
        allowed_actions=actions,
    )


def read_history(
    db: Session, actor_id: UUID, contract_id: UUID, limit: int, offset: int,
) -> schemas.RoundList:
    rows, total = repository.list_rounds(db, contract_id, actor_id, limit, offset)
    return schemas.RoundList(
        items=[schemas.RoundSummary.model_validate(row) for row in rows],
        total=total, limit=limit, offset=offset,
    )


def read_round(
    db: Session, actor_id: UUID, contract_id: UUID, review_id: UUID,
) -> schemas.RoundDetails:
    review, rows = repository.round_rows(db, contract_id, actor_id, review_id)
    return schemas.RoundDetails(
        **schemas.RoundSummary.model_validate(review).model_dump(),
        rooms_snapshot=review.rooms_snapshot,
        items=[_item_details(position, photo, []) for position, photo in _sorted_items(rows)],
    )
