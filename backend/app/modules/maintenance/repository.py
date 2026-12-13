"""Запросы обслуживания. Транзакцией управляет вызывающий сервис."""

import logging
from dataclasses import dataclass
from uuid import UUID

from sqlalchemy import and_, func, or_, select
from sqlalchemy.orm import Session

from app.core.exceptions import InvalidStateError, NotFoundError
from app.modules.acts.enums import ActKind, ActRevisionState
from app.modules.acts.models import Act, ActRevision, ActSignature
from app.modules.acts.security import snapshot_digest
from app.modules.contracts.enums import ContractRole, ContractStatus
from app.modules.contracts.models import Contract, ContractParticipant
from app.modules.contracts.permissions import ContractPermission as Permission
from app.modules.contracts.permissions import require_contract_permission
from app.modules.inventory.enums import InventoryStatus
from app.modules.inventory.models import Inventory, InventoryItem, InventoryRoom
from app.modules.inventory.revisions import lock_inventory_for_action
from app.modules.inventory.schemas import MAX_REVISION
from app.modules.maintenance import schemas as dto
from app.modules.maintenance.enums import MaintenanceStatus, Phase
from app.modules.maintenance.exceptions import VersionConflict
from app.modules.maintenance.models import MaintenancePhoto as Photo
from app.modules.maintenance.models import MaintenanceRequest as Ticket
from app.modules.users.models import User

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class Access:
    contract_id: UUID
    actor_id: UUID
    role: ContractRole
    lifecycle: ContractStatus
    inventory_id: UUID


def access(db: Session, actor: UUID, contract: UUID, permission=Permission.READ_MAINTENANCE,
           *, lock=False) -> Access:
    if lock:
        lock_inventory_for_action(db, contract, actor, permission)
    member = require_contract_permission(db, contract, actor, permission)
    row = db.execute(
        select(Contract.lifecycle_status, Inventory.id, Inventory.status)
        .join(Inventory, Inventory.contract_id == Contract.id).where(Contract.id == contract),
    ).one_or_none()
    if row is None or row.status != InventoryStatus.LOCKED:
        raise InvalidStateError("Нет зафиксированной описи")
    return Access(contract, actor, member.role, row.lifecycle_status, row.id)


def item_context(db: Session, ctx: Access, item_id: UUID,
                 revision_id: UUID | None = None) -> dto.ItemContext:
    row = db.execute(
        select(InventoryItem, InventoryRoom.name)
        .join(InventoryRoom, InventoryRoom.id == InventoryItem.room_id)
        .where(InventoryItem.id == item_id, InventoryItem.inventory_id == ctx.inventory_id)
        .execution_options(populate_existing=True),
    ).one_or_none()
    if row is None:
        raise NotFoundError()
    item, room_name = row
    revision = db.scalar(
        select(ActRevision).join(Act, Act.id == ActRevision.act_id)
        .join(Inventory, Inventory.contract_id == Act.contract_id)
        .where(Act.contract_id == ctx.contract_id, Act.kind == ActKind.MOVE_IN,
               ActRevision.state == ActRevisionState.SIGNED,
               ActRevision.finalized_inventory_revision == Inventory.revision)
        .execution_options(populate_existing=True),
    )
    if revision is None or (revision_id is not None and revision_id != revision.id):
        raise InvalidStateError("Нет подписанной редакции акта заселения")
    roles = set(db.scalars(
        select(ActSignature.role)
        .join(ContractParticipant, and_(
            ContractParticipant.contract_id == ctx.contract_id,
            ContractParticipant.user_id == ActSignature.user_id,
            ContractParticipant.role == ActSignature.role,
        ))
        .where(ActSignature.revision_id == revision.id, ActSignature.revoked_at.is_(None)),
    ))
    snapshot = revision.snapshot
    if not (
        roles == {ContractRole.OWNER, ContractRole.TENANT}
        and snapshot_digest(snapshot) == revision.sha256
        and snapshot.get("kind") == "MOVE_IN"
        and snapshot.get("contract", {}).get("id") == str(ctx.contract_id)
        and snapshot.get("inventory_id") == str(ctx.inventory_id)
        and snapshot.get("inventory_revision") == revision.inventory_revision
        and any(
            entry.get("item_id") == str(item.id) and entry.get("room_id") == str(item.room_id)
            for entry in snapshot.get("review", {}).get("items", [])
        )
    ):
        logger.warning("Нарушена связь с подписанным актом %s", revision.id)
        raise InvalidStateError("Не подтверждена связь предмета с актом заселения")
    return dto.ItemContext(
        contract_id=ctx.contract_id, inventory_item_id=item.id, inventory_room_id=item.room_id,
        item_name=item.name, room_name=room_name, original_condition=item.condition,
        move_in_revision_id=revision.id,
    )


def visible(actor: UUID):
    """Участие и приватность проверяются в том же снимке, что и данные заявки."""
    return (
        select(Ticket).join(InventoryItem, InventoryItem.id == Ticket.inventory_item_id)
        .join(Inventory, Inventory.id == InventoryItem.inventory_id)
        .join(Contract, Contract.id == Inventory.contract_id)
        .join(ContractParticipant, ContractParticipant.contract_id == Contract.id)
        .join(User, User.id == ContractParticipant.user_id)
        .where(
            User.id == actor, User.deactivated_at.is_(None),
            Contract.lifecycle_status.in_(
                (ContractStatus.ACTIVE, ContractStatus.CHECKOUT, ContractStatus.ARCHIVED),
            ),
            or_(Ticket.submitted_at.is_not(None), and_(
                Ticket.created_by_user_id == actor, ContractParticipant.role == ContractRole.TENANT,
            )),
        ).execution_options(populate_existing=True)
    )


def get_ticket(db: Session, actor: UUID, contract: UUID, request_id: UUID,
               *, lock=False) -> Ticket:
    query = visible(actor).where(Contract.id == contract, Ticket.id == request_id)
    if lock:
        query = query.with_for_update(of=Ticket)
    ticket = db.scalar(query)
    if ticket is None:
        raise NotFoundError()
    return ticket


def lock_request(db: Session, actor: UUID, contract: UUID, request_id: UUID,
                 permission: Permission):
    # Не раскрываем черновик владельцу даже через ошибку роли.
    get_ticket(db, actor, contract, request_id)
    ctx = access(db, actor, contract, permission, lock=True)
    ticket = get_ticket(db, actor, contract, request_id, lock=True)
    item = item_context(db, ctx, ticket.inventory_item_id, ticket.move_in_revision_id)
    return ctx, ticket, item


def check_version(ticket: Ticket, expected: int) -> None:
    if ticket.version != expected:
        raise VersionConflict(ticket.version)
    if ticket.version >= MAX_REVISION:
        raise InvalidStateError("Достигнут предел версии заявки")


def request_counts(db: Session, inventory_id: UUID):
    return db.execute(
        select(func.count(), func.count().filter(Ticket.status == MaintenanceStatus.DRAFT))
        .select_from(Ticket).join(InventoryItem, InventoryItem.id == Ticket.inventory_item_id)
        .where(InventoryItem.inventory_id == inventory_id),
    ).one()


def photos(db: Session, request_id: UUID) -> list[Photo]:
    return list(db.scalars(select(Photo).where(Photo.request_id == request_id)
                           .order_by(Photo.received_at, Photo.id)))


def photo_usage(db: Session, inventory_id: UUID, request_id: UUID, phase: Phase):
    return db.execute(
        select(
            func.count().filter(Photo.request_id == request_id, Photo.phase == phase),
            func.coalesce(func.sum(Photo.size_bytes), 0),
        ).select_from(Photo).join(Ticket, Ticket.id == Photo.request_id)
        .join(InventoryItem, InventoryItem.id == Ticket.inventory_item_id)
        .where(InventoryItem.inventory_id == inventory_id),
    ).one()
