from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.exceptions import NotFoundError
from app.modules.contracts.models import Contract, ContractParticipant
from app.modules.invitations.enums import InvitationStatus
from app.modules.invitations.models import ContractInvitation


def lock_contract(db: Session, contract_id: UUID) -> Contract:
    contract = db.get(Contract, contract_id, with_for_update=True, populate_existing=True)
    if contract is None:
        raise NotFoundError()
    return contract


def get_invitation(
    db: Session, contract_id: UUID, invitation_id: UUID, *, lock: bool = False,
) -> ContractInvitation:
    statement = select(ContractInvitation).where(
        ContractInvitation.contract_id == contract_id, ContractInvitation.id == invitation_id,
    )
    if lock:
        statement = statement.with_for_update().execution_options(populate_existing=True)
    invitation = db.scalar(statement)
    if invitation is None:
        raise NotFoundError()
    return invitation


def get_pending(db: Session, contract_id: UUID) -> ContractInvitation | None:
    return db.scalar(
        select(ContractInvitation)
        .where(
            ContractInvitation.contract_id == contract_id,
            ContractInvitation.status == InvitationStatus.PENDING,
        )
        .with_for_update()
        .execution_options(populate_existing=True),
    )


def list_invitations(
    db: Session, contract_id: UUID, limit: int, offset: int,
) -> tuple[list[ContractInvitation], int]:
    condition = ContractInvitation.contract_id == contract_id
    items = list(db.scalars(
        select(ContractInvitation)
        .where(condition)
        .order_by(ContractInvitation.created_at.desc(), ContractInvitation.id.desc())
        .offset(offset)
        .limit(limit),
    ))
    total = db.scalar(select(func.count()).select_from(ContractInvitation).where(condition))
    return items, total or 0


def get_participants(db: Session, contract_id: UUID) -> list[ContractParticipant]:
    return list(db.scalars(
        select(ContractParticipant).where(ContractParticipant.contract_id == contract_id),
    ))
