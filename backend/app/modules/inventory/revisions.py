"""Общий протокол изменения исходной описи для Inventory API и Media API.

Вызывающий сервис владеет транзакцией: эти функции не делают commit/rollback.
Не держите блокировки во время загрузки или удаления файлов во внешнем хранилище.
"""

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.exceptions import InvalidStateError, RevisionConflictError
from app.modules.auth.errors import AuthError
from app.modules.contracts.permissions import require_inventory_editable
from app.modules.contracts.repository import lock_contract
from app.modules.inventory.models import Inventory
from app.modules.inventory.repository import get_inventory_for_contract
from app.modules.inventory.schemas import MAX_REVISION
from app.modules.users.models import User


def lock_editable_inventory(db: Session, contract_id: UUID, actor_id: UUID) -> Inventory:
    """Проверяет доступ и берёт свежие блокировки Contract → Inventory → User.

    Вариант без сравнения ревизии нужен, например, для поиска результата ранее
    выполненной операции Media. Для новой мутации обязательно вызовите
    check_inventory_revision либо используйте lock_inventory_for_edit.
    """
    # Не даём посторонним и участникам без права записи блокировать чужие данные.
    require_inventory_editable(db, contract_id, actor_id)
    lock_contract(db, contract_id)
    inventory = get_inventory_for_contract(db, contract_id, lock=True)
    # После ожидания lock статус договора, роль и состояние описи могли измениться.
    require_inventory_editable(db, contract_id, actor_id)
    # Согласовано с сервисами properties/contracts: деактивация не должна
    # завершиться между последней проверкой аккаунта и commit изменения.
    active_id = db.scalar(
        select(User.id).where(User.id == actor_id, User.deactivated_at.is_(None))
        .with_for_update(read=True, of=User),
    )
    if active_id is None:
        raise AuthError("UNAUTHORIZED")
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
