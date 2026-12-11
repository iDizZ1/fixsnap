"""Запросы к договорам. Репозиторий не управляет транзакциями."""

from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from sqlalchemy import Select, and_, func, or_, select
from sqlalchemy.orm import Session, aliased, joinedload

from app.core.exceptions import NotFoundError
from app.modules.contracts.enums import ContractRole, ContractStatus
from app.modules.contracts.models import Contract, ContractParticipant
from app.modules.inventory.models import Inventory, InventoryItem
from app.modules.invitations.enums import InvitationStatus
from app.modules.invitations.models import ContractInvitation
from app.modules.properties.models import Property
from app.modules.reviews.repository import ReviewFacts, fact_columns
from app.modules.users.models import User


@dataclass(frozen=True)
class ContractView:
    contract: Contract
    property: Property
    inventory: Inventory | None
    my_role: ContractRole
    has_tenant: bool
    has_items: bool
    has_pending_invitation: bool
    has_expired_invitation: bool
    review_facts: ReviewFacts


def _accessible_query(
    actor_id: UUID, now: datetime, *, role: ContractRole | None = None,
) -> Select:
    # Выбираем только договоры с участием активного пользователя. Управление
    # квартирой и авторство договора сами по себе не дают права его читать.
    membership = aliased(ContractParticipant)
    has_tenant = select(ContractParticipant.id).where(
        ContractParticipant.contract_id == Contract.id,
        ContractParticipant.role == ContractRole.TENANT,
    ).correlate(Contract).exists()
    has_items = select(InventoryItem.id).where(
        InventoryItem.inventory_id == Inventory.id,
    ).correlate(Inventory).exists()
    pending = select(ContractInvitation.id).where(
        ContractInvitation.contract_id == Contract.id,
        ContractInvitation.status == InvitationStatus.PENDING,
        ContractInvitation.expires_at > now,
    ).correlate(Contract).exists()
    expired = select(ContractInvitation.id).where(
        ContractInvitation.contract_id == Contract.id,
        or_(
            ContractInvitation.status == InvitationStatus.EXPIRED,
            and_(
                ContractInvitation.status == InvitationStatus.PENDING,
                ContractInvitation.expires_at <= now,
            ),
        ),
    ).correlate(Contract).exists()
    statement = (
        select(
            Contract, Property, Inventory, membership.role, has_tenant, has_items, pending, expired,
            *fact_columns(),
        )
        .join(membership, membership.contract_id == Contract.id)
        .join(User, User.id == membership.user_id)
        .join(Property, Property.id == Contract.property_id)
        .outerjoin(Inventory, Inventory.contract_id == Contract.id)
        .where(membership.user_id == actor_id, User.deactivated_at.is_(None))
        .execution_options(populate_existing=True)
    )
    if role is not None:
        statement = statement.where(membership.role == role)
    return statement


def get_accessible_contract(
    db: Session, contract_id: UUID, actor_id: UUID, *, now: datetime,
) -> ContractView | None:
    # Участники и их профиль читаются в том же SQL-снимке, что статус договора.
    statement = _accessible_query(actor_id, now).where(Contract.id == contract_id).options(
        joinedload(Contract.participants).joinedload(ContractParticipant.user),
    )
    row = db.execute(statement).unique().one_or_none()
    return ContractView(*row[:8], ReviewFacts(*row[8:])) if row is not None else None


def list_accessible_contracts(
    db: Session, actor_id: UUID, *, now: datetime,
    role: ContractRole | None = None, status: ContractStatus | None = None,
    property_id: UUID | None = None, limit: int = 20, offset: int = 0,
) -> tuple[list[ContractView], int]:
    # Уникальность пары contract_id/user_id обеспечивает ровно одну строку договора.
    # Обе выборки ограничены одним и тем же членством и фильтрами.
    statement = _accessible_query(actor_id, now, role=role)
    if status is not None:
        statement = statement.where(Contract.lifecycle_status == status)
    if property_id is not None:
        statement = statement.where(Contract.property_id == property_id)
    total = db.scalar(select(func.count()).select_from(statement.subquery())) or 0
    rows = db.execute(
        statement.order_by(Contract.created_at.desc(), Contract.id.desc())
        .limit(limit).offset(offset),
    )
    return [ContractView(*row[:8], ReviewFacts(*row[8:])) for row in rows], total


def lock_contract(db: Session, contract_id: UUID) -> Contract:
    """Вызывается только после предварительной проверки прав на договор."""
    contract = db.get(Contract, contract_id, with_for_update=True, populate_existing=True)
    if contract is None:
        raise NotFoundError("Договор не найден")
    return contract


def close_pending_invitations(db: Session, contract_id: UUID, *, now: datetime) -> None:
    """Под блокировкой договора закрывает приглашения в транзакции отмены."""
    rows = db.execute(
        select(ContractInvitation, ContractInvitation.expires_at <= now)
        .where(
            ContractInvitation.contract_id == contract_id,
            ContractInvitation.status == InvitationStatus.PENDING,
        )
        .order_by(ContractInvitation.id)
        .with_for_update(of=ContractInvitation)
        .execution_options(populate_existing=True),
    )
    for invitation, expired in rows:
        if expired:
            invitation.status = InvitationStatus.EXPIRED
        else:
            invitation.status = InvitationStatus.REVOKED
            invitation.revoked_at = max(now, invitation.created_at)
