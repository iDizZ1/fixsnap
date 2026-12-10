"""Бизнес-операции с договорами. Сервисы владеют транзакцией записи."""

from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.exceptions import (
    BusinessValidationError,
    InvalidStateError,
    NotFoundError,
    PermissionDeniedError,
)
from app.modules.auth.errors import AuthError
from app.modules.contracts import repository
from app.modules.contracts.enums import ContractRole, ContractStatus
from app.modules.contracts.models import Contract, ContractParticipant
from app.modules.contracts.permissions import (
    ContractPermission,
    get_allowed_actions_for_state,
    require_contract_permission,
)
from app.modules.contracts.repository import ContractView
from app.modules.contracts.schemas import (
    ContractCreate,
    ContractCreated,
    ContractDetails,
    ContractDisplayStatus,
    ContractList,
    ContractSummary,
    ContractUpdate,
    ParticipantDetails,
    ParticipantList,
)
from app.modules.inventory.enums import InventoryStatus
from app.modules.inventory.models import Inventory
from app.modules.properties import repository as property_repository
from app.modules.properties.schemas import PropertySummary
from app.modules.reviews import repository as review_repository
from app.modules.reviews.service import is_review_ready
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
    """Проекция состояния договора и текущего раунда согласования."""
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
        if is_review_ready(view.review_facts, status, view.inventory.status):
            return ContractDisplayStatus.READY_FOR_SIGNATURE
        if view.inventory.status == InventoryStatus.IN_REVIEW and view.review_facts.has_disputed:
            return ContractDisplayStatus.HAS_DISPUTES
        return ContractDisplayStatus.UNDER_REVIEW
    if (
        view.inventory is not None and view.review_facts.meets_submission_requirements
        and not view.review_facts.has_open_round
    ):
        return ContractDisplayStatus.READY_FOR_REVIEW
    if view.has_items and not view.has_tenant:
        return ContractDisplayStatus.NO_TENANT
    return ContractDisplayStatus.DRAFT_INVENTORY


def _allowed_actions(view: ContractView) -> list[ContractPermission]:
    inventory_status = view.inventory.status if view.inventory is not None else None
    actions = set(get_allowed_actions_for_state(
        view.my_role, view.contract.lifecycle_status, inventory_status,
    ))
    actions.difference_update(review_repository.REVIEW_ACTIONS)
    if inventory_status is not None:
        actions.update(review_repository.allowed_actions(
            view.my_role, view.contract.lifecycle_status, inventory_status, view.review_facts,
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


def list_my_contracts(
    db: Session, actor: User, *, role: ContractRole | None = None,
    status: ContractStatus | None = None, property_id: UUID | None = None,
    limit: int = 20, offset: int = 0,
) -> ContractList:
    actor_id = actor.id
    views, total = repository.list_accessible_contracts(
        db, actor_id, now=datetime.now(UTC), role=role, status=status,
        property_id=property_id, limit=limit, offset=offset,
    )
    return ContractList(
        items=[_summary(view, actor_id) for view in views], total=total,
        limit=limit, offset=offset,
    )


def get_contract(db: Session, actor: User, contract_id: UUID) -> ContractDetails:
    actor_id = actor.id
    require_contract_permission(db, contract_id, actor_id, ContractPermission.READ_CONTRACT)
    return _details(_require_view(db, contract_id, actor_id), actor_id)


def _lock_for_action(
    db: Session, contract_id: UUID, actor_id: UUID, permission: ContractPermission,
) -> Contract:
    # Порядок: проверка прав -> Contract FOR UPDATE -> повторная проверка.
    # Тот же корневой lock используют приглашения и будущие изменения описи.
    require_contract_permission(db, contract_id, actor_id, permission)
    contract = repository.lock_contract(db, contract_id)
    require_contract_permission(db, contract_id, actor_id, permission)
    _require_active_actor(db, actor_id)
    return contract


def _require_draft_inventory(view: ContractView) -> None:
    if view.inventory is not None and view.inventory.status != InventoryStatus.DRAFT:
        raise InvalidStateError("Условия недоступны для изменения после отправки описи на проверку")


def update_contract_terms(
    db: Session, actor: User, contract_id: UUID, data: ContractUpdate,
) -> ContractDetails:
    actor_id = actor.id
    try:
        contract = _lock_for_action(
            db, contract_id, actor_id, ContractPermission.UPDATE_CONTRACT_TERMS,
        )
        _require_draft_inventory(_require_view(db, contract_id, actor_id))
        changes = data.model_dump(exclude_unset=True)
        starts_on = changes.get("starts_on", contract.starts_on)
        ends_on = changes.get("ends_on", contract.ends_on)
        # Сравниваем с сохранённой второй датой даже при обновлении только одной.
        if starts_on is not None and ends_on is not None and ends_on <= starts_on:
            raise BusinessValidationError("Дата выезда должна быть позже даты заезда")
        for field, value in changes.items():
            setattr(contract, field, value)
        db.flush()
        result = _details(_require_view(db, contract_id, actor_id), actor_id)
        db.commit()
    except Exception:
        db.rollback()
        raise
    return result


def get_contract_participants(
    db: Session, actor: User, contract_id: UUID,
) -> ParticipantList:
    actor_id = actor.id
    require_contract_permission(db, contract_id, actor_id, ContractPermission.READ_PARTICIPANTS)
    return ParticipantList(items=_participants(_require_view(db, contract_id, actor_id)))


def cancel_contract_draft(db: Session, actor: User, contract_id: UUID) -> ContractDetails:
    """Отменяет черновик без арендатора, сохраняя историю договора и описи."""
    actor_id = actor.id
    try:
        contract = _lock_for_action(db, contract_id, actor_id, ContractPermission.CANCEL_CONTRACT)
        view = _require_view(db, contract_id, actor_id)
        _require_draft_inventory(view)
        if view.has_tenant:
            raise InvalidStateError("Нельзя отменить черновик с присоединившимся арендатором")
        # Приглашения используют тот же Contract FOR UPDATE. Принятие и отмена
        # не могут завершиться одновременно для одного договора.
        contract.lifecycle_status = ContractStatus.CANCELLED
        repository.close_pending_invitations(db, contract_id, now=datetime.now(UTC))
        db.flush()
        result = _details(_require_view(db, contract_id, actor_id), actor_id)
        db.commit()
    except Exception:
        db.rollback()
        raise
    return result
