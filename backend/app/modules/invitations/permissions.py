from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.exceptions import NotFoundError, PermissionDeniedError
from app.modules.contracts.enums import ContractRole
from app.modules.contracts.models import ContractParticipant


def require_contract_owner(db: Session, contract_id: UUID, actor_id: UUID) -> None:
    """Проверка роли до подключения общего интерфейса contracts."""
    role = db.scalar(
        select(ContractParticipant.role).where(
            ContractParticipant.contract_id == contract_id,
            ContractParticipant.user_id == actor_id,
        ),
    )
    if role is None:
        raise NotFoundError()
    if role != ContractRole.OWNER:
        raise PermissionDeniedError()
