"""Бизнес-операции с договорами. Сервисы владеют транзакцией записи."""

from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.exceptions import NotFoundError, PermissionDeniedError
from app.modules.auth.errors import AuthError
from app.modules.contracts import repository
from app.modules.contracts.enums import ContractRole, ContractStatus
from app.modules.contracts.models import Contract, ContractParticipant
from app.modules.contracts.permissions import ContractPermission, get_allowed_actions_for_state
from app.modules.contracts.repository import ContractView
from app.modules.contracts.schemas import (
    ContractCreate,
    ContractCreated,
    ContractDetails,
    ContractDisplayStatus,
    ContractSummary,
    ParticipantDetails,
)
from app.modules.inventory.enums import InventoryStatus
from app.modules.inventory.models import Inventory
from app.modules.properties import repository as property_repository
from app.modules.properties.schemas import PropertySummary
from app.modules.users.models import User


def _require_active_actor(db: Session, actor_id: UUID) -> None:
    # Как в properties: до commit защищаем аккаунт от параллельной деактивации.
    active_id = db.scalar(
        select(User.id).where(User.id == actor_id, User.deactivated_at.is_(None))
        .with_for_update(read=True, of=User),
    )
    if active_id is None:
        raise AuthError("UNAUTHORIZED")


def _require_view(db: Session, contract_id: UUID, actor_id: UUID) -> ContractView:
    view = repository.get_accessible_contract(db, contract_id, actor_id, now=datetime.now(UTC))
    if view is None:
        raise NotFoundError("Договор не найден")
    return view


def get_display_status(view: ContractView) -> ContractDisplayStatus:
    """Проекция для интерфейса; готовность к подписанию появится позже."""
    status = view.contract.lifecycle_status
    if status == ContractStatus.ACTIVE:
        return ContractDisplayStatus.ACTIVE
    if status == ContractStatus.CHECKOUT:
        return ContractDisplayStatus.CHECKOUT_WINDOW
    if status == ContractStatus.ARCHIVED:
        return ContractDisplayStatus.ARCHIVED
    if status == ContractStatus.CANCELLED:
        return ContractDisplayStatus.CANCELLED
    if view.inventory is not None and view.inventory.status != InventoryStatus.DRAFT:
        # LOCKED сам по себе ещё не означает, что акт подготовлен или подписан.
        return ContractDisplayStatus.UNDER_REVIEW
    if view.has_items and not view.has_tenant:
        return ContractDisplayStatus.NO_TENANT
    return ContractDisplayStatus.DRAFT_INVENTORY


def _allowed_actions(view: ContractView) -> list[ContractPermission]:
    inventory_status = view.inventory.status if view.inventory is not None else None
    actions = set(get_allowed_actions_for_state(
        view.my_role, view.contract.lifecycle_status, inventory_status,
    ))
    # Договорные разрешения задают верхнюю границу, бизнес-условия сужают её.
    if inventory_status not in {None, InventoryStatus.DRAFT}:
        actions.discard(ContractPermission.UPDATE_CONTRACT_TERMS)
        actions.discard(ContractPermission.CANCEL_CONTRACT)
    if view.has_tenant:
        actions.discard(ContractPermission.CANCEL_CONTRACT)
        actions.discard(ContractPermission.CREATE_INVITATION)
        actions.discard(ContractPermission.REISSUE_INVITATION)
    if view.has_pending_invitation:
        actions.discard(ContractPermission.CREATE_INVITATION)
    else:
        actions.discard(ContractPermission.REVOKE_INVITATION)
        if not view.has_expired_invitation:
            actions.discard(ContractPermission.REISSUE_INVITATION)
    return [action for action in ContractPermission if action in actions]


def _summary(view: ContractView, actor_id: UUID) -> ContractSummary:
    contract, property_, inventory = view.contract, view.property, view.inventory
    return ContractSummary(
        id=contract.id,
        property_id=property_.id,
        property=PropertySummary(
            id=property_.id,
            city=property_.city,
            address_line=property_.address_line,
            timezone=property_.timezone,
            area_m2=property_.area_m2,
            residential_room_count=property_.residential_room_count,
            can_edit=property_.manager_user_id == actor_id,
        ),
        starts_on=contract.starts_on,
        ends_on=contract.ends_on,
        deposit_minor=contract.deposit_minor,
        currency=contract.currency,
        lifecycle_status=contract.lifecycle_status,
        display_status=get_display_status(view),
        my_role=view.my_role,
        inventory_id=inventory.id if inventory is not None else None,
        inventory_status=inventory.status if inventory is not None else None,
        inventory_revision=inventory.revision if inventory is not None else None,
        allowed_actions=_allowed_actions(view),
        created_at=contract.created_at,
        updated_at=contract.updated_at,
        archived_at=contract.archived_at,
    )


def _participants(view: ContractView) -> list[ParticipantDetails]:
    # Не возвращаем телефоны, email, сведения о сессиях и данные приглашений.
    return [
        ParticipantDetails(
            user_id=item.user_id, role=item.role, full_name=item.user.full_name,
            joined_at=item.joined_at,
        )
        for item in sorted(view.contract.participants, key=lambda item: (item.role, item.user_id))
    ]


def _details(view: ContractView, actor_id: UUID) -> ContractDetails:
    return ContractDetails(
        **_summary(view, actor_id).model_dump(), participants=_participants(view),
    )


def create_contract_draft(
    db: Session, actor: User, property_id: UUID, data: ContractCreate,
) -> ContractCreated:
    """Создаёт независимый черновик, OWNER и исходную опись одним commit."""
    actor_id = actor.id
    try:
        # Чужие запросы не должны блокировать карточку квартиры.
        property_ = property_repository.get_accessible_property(db, property_id, actor_id)
        if property_ is None:
            raise NotFoundError("Квартира не найдена")
        if property_.manager_user_id != actor_id:
            raise PermissionDeniedError()
        property_ = property_repository.get_managed_property(db, property_id, actor_id, lock=True)
        if property_ is None:
            raise NotFoundError("Квартира не найдена")
        _require_active_actor(db, actor_id)
        # Допускаем подготовку следующего черновика во время текущей аренды.
        contract = Contract(
            property_id=property_id, created_by_user_id=actor_id,
            lifecycle_status=ContractStatus.DRAFT, **data.model_dump(),
        )
        participant = ContractParticipant(
            contract=contract, user_id=actor_id, role=ContractRole.OWNER,
        )
        inventory = Inventory(contract=contract, status=InventoryStatus.DRAFT, revision=1)
        db.add_all([contract, participant, inventory])
        db.flush()
        result = ContractCreated(
            property_id=property_id, contract_id=contract.id,
            inventory_id=inventory.id, inventory_revision=inventory.revision,
            contract=_details(_require_view(db, contract.id, actor_id), actor_id),
        )
        db.commit()
    except Exception:
        db.rollback()
        raise
    return result
