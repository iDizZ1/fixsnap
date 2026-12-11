"""Общий протокол изменения исходной описи для Inventory API и Media API.

Вызывающий сервис владеет транзакцией: эти функции не делают commit/rollback.
Не держите блокировки во время загрузки или удаления файлов во внешнем хранилище.
"""

from functools import partial
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.exceptions import InvalidStateError, RevisionConflictError
from app.modules.auth.errors import AuthError
from app.modules.contracts.models import ContractParticipant
from app.modules.contracts.permissions import (
    ContractPermission,
    require_contract_permission,
    require_inventory_editable,
)
from app.modules.contracts.repository import lock_contract
from app.modules.inventory.models import Inventory
from app.modules.inventory.repository import get_inventory_for_contract
from app.modules.inventory.schemas import MAX_REVISION
from app.modules.users.models import User


def lock_editable_inventory(db: Session, contract_id: UUID, actor_id: UUID) -> Inventory:
    """Блокирует редактируемую опись, оставляя проверку ревизии вызывающему."""
    return lock_inventory_for_action(db, contract_id, actor_id, ContractPermission.EDIT_INVENTORY)


def lock_inventory_for_action(
    db: Session, contract_id: UUID, actor_id: UUID, permission: ContractPermission,
    expected_revision: int | None = None,
) -> Inventory:
    """Берёт корневые блокировки с повторной проверкой разрешения команды."""
    editing = permission == ContractPermission.EDIT_INVENTORY
    require_permission = (
        require_inventory_editable if editing
        else partial(require_contract_permission, permission=permission)
    )
    require_permission(db, contract_id, actor_id)
    lock_contract(db, contract_id)
    inventory = get_inventory_for_contract(db, contract_id, lock=True)
    require_permission(db, contract_id, actor_id)
    if editing:
        actor_active = db.scalar(
            select(User.id).where(User.id == actor_id, User.deactivated_at.is_(None))
            .with_for_update(read=True, of=User),
        ) is not None
    else:
        users = db.execute(
            select(User.id, User.deactivated_at)
            .join(ContractParticipant, ContractParticipant.user_id == User.id)
            .where(ContractParticipant.contract_id == contract_id)
            .order_by(User.id).with_for_update(read=True, of=User),
        )
        actor_active = any(user_id == actor_id and inactive_since is None
                           for user_id, inactive_since in users)
    if not actor_active:
        raise AuthError("UNAUTHORIZED")
    if expected_revision is not None:
        check_inventory_revision(inventory, expected_revision)
    return inventory


def check_inventory_revision(inventory: Inventory, expected_revision: int) -> None:
    """Сравнивает ревизию только после получения актуальной записи под lock."""
    if inventory.revision != expected_revision:
        raise RevisionConflictError(inventory.revision)


def lock_inventory_for_edit(
    db: Session, contract_id: UUID, actor_id: UUID, expected_revision: int,
) -> Inventory:
    """Общий вход для новой мутации, включая финализацию загрузки фото."""
    inventory = lock_editable_inventory(db, contract_id, actor_id)
    check_inventory_revision(inventory, expected_revision)
    return inventory


def bump_inventory_revision(inventory: Inventory) -> int:
    """Увеличивает ревизию ровно один раз после прикладного изменения.

    Опись должна быть заблокирована в той же транзакции. При rollback
    новая ревизия откатывается вместе с изменением дочерних записей.
    """
    if inventory.revision >= MAX_REVISION:
        raise InvalidStateError("Достигнут предел ревизии описи")
    inventory.revision += 1
    return inventory.revision
