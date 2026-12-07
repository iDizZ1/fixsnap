"""Проверки доступа к конкретному договору, без управления транзакциями."""

from uuid import UUID

from sqlalchemy import Select, select
from sqlalchemy.orm import Session

from app.core.exceptions import NotFoundError, PermissionDeniedError
from app.modules.contracts.enums import ContractRole
from app.modules.contracts.models import ContractParticipant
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
