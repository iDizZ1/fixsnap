"""Проверки доступа к конкретному договору, без управления транзакциями."""

from enum import StrEnum
from uuid import UUID

from sqlalchemy import Select, select
from sqlalchemy.orm import Session

from app.core.exceptions import InvalidStateError, NotFoundError, PermissionDeniedError
from app.modules.contracts.enums import ContractRole, ContractStatus
from app.modules.contracts.models import Contract, ContractParticipant
from app.modules.inventory.enums import InventoryStatus
from app.modules.inventory.models import Inventory
from app.modules.users.models import User


def _member_query(
    contract_id: UUID, actor_id: UUID,
) -> Select[tuple[ContractParticipant]]:
    # Роль определяется только участием в договоре, а не автором или владельцем квартиры.
    return (
        select(ContractParticipant)
        .join(User, User.id == ContractParticipant.user_id)
        .where(
            ContractParticipant.contract_id == contract_id,
            ContractParticipant.user_id == actor_id,
            User.deactivated_at.is_(None),
        )
        .execution_options(populate_existing=True)
    )


def get_contract_participant(
    db: Session, contract_id: UUID, actor_id: UUID,
) -> ContractParticipant | None:
    """Возвращает участие активного аккаунта или None, не раскрывая чужой договор."""
    return db.scalar(_member_query(contract_id, actor_id))


def require_contract_member(
    db: Session, contract_id: UUID, actor_id: UUID,
) -> ContractParticipant:
    """Требует участия; неизвестный и чужой договор дают одинаковую ошибку."""
    participant = get_contract_participant(db, contract_id, actor_id)
    if participant is None:
        raise NotFoundError("Договор не найден")
    return participant


def require_contract_role(
    db: Session, contract_id: UUID, actor_id: UUID, role: ContractRole,
) -> ContractParticipant:
    """Проверяет роль участника; статус договора проверяет вызывающий сервис."""
    participant = require_contract_member(db, contract_id, actor_id)
    if participant.role != role:
        raise PermissionDeniedError()
    return participant


class ContractPermission(StrEnum):
    READ_INSPECTIONS = "READ_INSPECTIONS"
    MANAGE_INSPECTIONS = "MANAGE_INSPECTIONS"
    CAPTURE_INSPECTIONS = "CAPTURE_INSPECTIONS"
    READ_MAINTENANCE = "READ_MAINTENANCE"
    MANAGE_MAINTENANCE_DRAFT = "MANAGE_MAINTENANCE_DRAFT"
    CANCEL_MAINTENANCE_DRAFT = "CANCEL_MAINTENANCE_DRAFT"
    RESPOND_MAINTENANCE = "RESPOND_MAINTENANCE"
    UPDATE_MAINTENANCE = "UPDATE_MAINTENANCE"
    READ_CONTRACT = "READ_CONTRACT"
    READ_PARTICIPANTS = "READ_PARTICIPANTS"
    UPDATE_CONTRACT_TERMS = "UPDATE_CONTRACT_TERMS"
    CANCEL_CONTRACT = "CANCEL_CONTRACT"
    READ_INVENTORY = "READ_INVENTORY"
    EDIT_INVENTORY = "EDIT_INVENTORY"
    CREATE_INVITATION = "CREATE_INVITATION"
    LIST_INVITATIONS = "LIST_INVITATIONS"
    REVOKE_INVITATION = "REVOKE_INVITATION"
    REISSUE_INVITATION = "REISSUE_INVITATION"
    SUBMIT_INVENTORY_FOR_REVIEW = "SUBMIT_INVENTORY_FOR_REVIEW"
    RETURN_INVENTORY_TO_DRAFT = "RETURN_INVENTORY_TO_DRAFT"
    CONFIRM_REVIEW_ITEM = "CONFIRM_REVIEW_ITEM"
    DISPUTE_REVIEW_ITEM = "DISPUTE_REVIEW_ITEM"
    ADD_REVIEW_ITEM = "ADD_REVIEW_ITEM"
    CONFIRM_REVIEW_ROOM = "CONFIRM_REVIEW_ROOM"
    RESOLVE_REVIEW_DISPUTE = "RESOLVE_REVIEW_DISPUTE"


_MEMBER_ROLES = frozenset({ContractRole.OWNER, ContractRole.TENANT})
_OWNER_ONLY = frozenset({ContractRole.OWNER})
_TENANT_ONLY = frozenset({ContractRole.TENANT})
_REVIEW_COMMAND_STATES = {
    ContractPermission.SUBMIT_INVENTORY_FOR_REVIEW: InventoryStatus.DRAFT,
    ContractPermission.RETURN_INVENTORY_TO_DRAFT: InventoryStatus.IN_REVIEW,
    ContractPermission.CONFIRM_REVIEW_ITEM: InventoryStatus.IN_REVIEW,
    ContractPermission.DISPUTE_REVIEW_ITEM: InventoryStatus.IN_REVIEW,
    ContractPermission.ADD_REVIEW_ITEM: InventoryStatus.IN_REVIEW,
    ContractPermission.CONFIRM_REVIEW_ROOM: InventoryStatus.IN_REVIEW,
    ContractPermission.RESOLVE_REVIEW_DISPUTE: InventoryStatus.IN_REVIEW,
}
_ROLES = {
    ContractPermission.READ_INSPECTIONS: _MEMBER_ROLES,
    ContractPermission.MANAGE_INSPECTIONS: _OWNER_ONLY,
    ContractPermission.CAPTURE_INSPECTIONS: _TENANT_ONLY,
    ContractPermission.READ_MAINTENANCE: _MEMBER_ROLES,
    ContractPermission.MANAGE_MAINTENANCE_DRAFT: _TENANT_ONLY,
    ContractPermission.CANCEL_MAINTENANCE_DRAFT: _TENANT_ONLY,
    ContractPermission.RESPOND_MAINTENANCE: _OWNER_ONLY,
    ContractPermission.UPDATE_MAINTENANCE: _MEMBER_ROLES,
    ContractPermission.READ_CONTRACT: _MEMBER_ROLES,
    ContractPermission.READ_PARTICIPANTS: _MEMBER_ROLES,
    ContractPermission.UPDATE_CONTRACT_TERMS: _OWNER_ONLY,
    ContractPermission.CANCEL_CONTRACT: _OWNER_ONLY,
    ContractPermission.READ_INVENTORY: _MEMBER_ROLES,
    ContractPermission.EDIT_INVENTORY: _OWNER_ONLY,
    ContractPermission.CREATE_INVITATION: _OWNER_ONLY,
    ContractPermission.LIST_INVITATIONS: _OWNER_ONLY,
    ContractPermission.REVOKE_INVITATION: _OWNER_ONLY,
    ContractPermission.REISSUE_INVITATION: _OWNER_ONLY,
    ContractPermission.SUBMIT_INVENTORY_FOR_REVIEW: _OWNER_ONLY,
    ContractPermission.RETURN_INVENTORY_TO_DRAFT: _OWNER_ONLY,
    ContractPermission.CONFIRM_REVIEW_ITEM: _TENANT_ONLY,
    ContractPermission.DISPUTE_REVIEW_ITEM: _TENANT_ONLY,
    ContractPermission.ADD_REVIEW_ITEM: _TENANT_ONLY,
    ContractPermission.CONFIRM_REVIEW_ROOM: _TENANT_ONLY,
    ContractPermission.RESOLVE_REVIEW_DISPUTE: _OWNER_ONLY,
}
_DRAFT_ONLY = frozenset({
    ContractPermission.UPDATE_CONTRACT_TERMS,
    ContractPermission.CANCEL_CONTRACT,
    ContractPermission.EDIT_INVENTORY,
    ContractPermission.CREATE_INVITATION,
    ContractPermission.REISSUE_INVITATION,
})
_INVENTORY_ACTIONS = frozenset({
    ContractPermission.READ_INVENTORY, ContractPermission.EDIT_INVENTORY,
})


def _get_access_context(
    db: Session, contract_id: UUID, actor_id: UUID,
) -> tuple[ContractParticipant, ContractStatus, InventoryStatus | None]:
    # Получаем роль и актуальные статусы одним запросом. Отсутствие описи допустимо.
    statement = (
        _member_query(contract_id, actor_id)
        .add_columns(Contract.lifecycle_status, Inventory.status)
        .join(Contract, Contract.id == ContractParticipant.contract_id)
        .outerjoin(Inventory, Inventory.contract_id == Contract.id)
    )
    row = db.execute(statement).one_or_none()
    if row is None:
        raise NotFoundError("Договор не найден")
    participant, contract_status, inventory_status = row
    return participant, contract_status, inventory_status


def _check_permission(
    role: ContractRole,
    contract_status: ContractStatus,
    inventory_status: InventoryStatus | None,
    permission: ContractPermission,
) -> None:
    if role not in _ROLES.get(permission, frozenset()):
        raise PermissionDeniedError()
    if permission in {
        ContractPermission.READ_INSPECTIONS,
        ContractPermission.READ_MAINTENANCE, ContractPermission.CANCEL_MAINTENANCE_DRAFT,
    }:
        if contract_status not in {
            ContractStatus.ACTIVE, ContractStatus.CHECKOUT, ContractStatus.ARCHIVED,
        }:
            raise InvalidStateError("Обслуживание недоступно до начала аренды")
    if permission in {
        ContractPermission.MANAGE_MAINTENANCE_DRAFT, ContractPermission.RESPOND_MAINTENANCE,
        ContractPermission.MANAGE_INSPECTIONS, ContractPermission.CAPTURE_INSPECTIONS,
        ContractPermission.UPDATE_MAINTENANCE,
    }:
        if contract_status != ContractStatus.ACTIVE or inventory_status != InventoryStatus.LOCKED:
            raise InvalidStateError("Нужен действующий договор с зафиксированной описью")
    if permission in _DRAFT_ONLY and contract_status != ContractStatus.DRAFT:
        raise InvalidStateError("Действие доступно только для черновика договора")
    if required_status := _REVIEW_COMMAND_STATES.get(permission):
        if contract_status != ContractStatus.DRAFT:
            raise InvalidStateError("Действие доступно только для черновика договора")
        if inventory_status is None:
            raise NotFoundError("Опись не найдена")
        if inventory_status != required_status:
            raise InvalidStateError("Действие недоступно в текущем состоянии описи")
    if permission in _INVENTORY_ACTIONS:
        if inventory_status is None:
            raise NotFoundError("Опись не найдена")
        if permission == ContractPermission.EDIT_INVENTORY:
            if inventory_status != InventoryStatus.DRAFT:
                raise InvalidStateError("Опись недоступна для редактирования")
        elif role == ContractRole.TENANT and inventory_status == InventoryStatus.DRAFT:
            raise PermissionDeniedError("Опись ещё не отправлена на проверку")


def require_contract_permission(
    db: Session, contract_id: UUID, actor_id: UUID, permission: ContractPermission,
) -> ContractParticipant:
    """Проверяет роль и состояние; не заменяет проверки бизнес-инвариантов.

    Перед изменением данных сервис блокирует договор и нужные дочерние записи,
    затем повторяет проверку в той же транзакции. Здесь не фиксируем транзакцию.
    """
    participant, contract_status, inventory_status = _get_access_context(db, contract_id, actor_id)
    _check_permission(participant.role, contract_status, inventory_status, permission)
    return participant


def get_allowed_actions(
    db: Session, contract_id: UUID, actor_id: UUID,
) -> tuple[ContractPermission, ...]:
    """Список разрешений по роли и состоянию, а не гарантия успеха операции."""
    participant, contract_status, inventory_status = _get_access_context(db, contract_id, actor_id)
    return get_allowed_actions_for_state(participant.role, contract_status, inventory_status)


def get_allowed_actions_for_state(
    role: ContractRole, contract_status: ContractStatus, inventory_status: InventoryStatus | None,
) -> tuple[ContractPermission, ...]:
    """Та же матрица для уже проверенного SQL-снимка списка или карточки."""
    allowed = []
    for permission in ContractPermission:
        try:
            _check_permission(role, contract_status, inventory_status, permission)
        except (NotFoundError, PermissionDeniedError, InvalidStateError):
            continue
        allowed.append(permission)
    return tuple(allowed)


def require_inventory_editable(
    db: Session, contract_id: UUID, actor_id: UUID,
) -> ContractParticipant:
    """Разрешает изменение исходной описи только OWNER в двух черновиках."""
    return require_contract_permission(db, contract_id, actor_id, ContractPermission.EDIT_INVENTORY)
