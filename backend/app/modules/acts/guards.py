"""Защита исходной описи после первой действующей подписи."""

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.acts.enums import ActKind, ActRevisionState
from app.modules.acts.exceptions import ActFrozenError
from app.modules.acts.models import Act, ActRevision, ActSignature


def active_signature_query(contract_id):
    return (
        select(ActSignature.id)
        .join(ActRevision, ActRevision.id == ActSignature.revision_id)
        .join(Act, Act.id == ActRevision.act_id)
        .where(
            Act.contract_id == contract_id, Act.kind == ActKind.MOVE_IN,
            ActRevision.state == ActRevisionState.PREPARED, ActSignature.revoked_at.is_(None),
        )
    )


def require_review_mutable(db: Session, contract_id: UUID) -> None:
    """Вызвать после общего Contract/Inventory lock, до мутации раунда."""
    if db.scalar(select(active_signature_query(contract_id).exists())):
        raise ActFrozenError()
