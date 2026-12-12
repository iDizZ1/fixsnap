"""Запросы актов. Управление транзакцией остаётся у сервиса."""

from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from sqlalchemy import func, select, true, update
from sqlalchemy.orm import Session

from app.core.exceptions import NotFoundError
from app.modules.acts.enums import ActKind, ActRevisionState
from app.modules.acts.models import Act, ActRevision, ActSignature, SignatureChallenge
from app.modules.contracts.enums import ContractRole
from app.modules.contracts.models import Contract, ContractParticipant
from app.modules.contracts.permissions import (
    ContractPermission,
    require_contract_permission,
    require_contract_role,
)
from app.modules.inventory import revisions
from app.modules.inventory.models import Inventory
from app.modules.properties.models import Property
from app.modules.reviews.repository import inventory_access, require_access
from app.modules.users.models import User


@dataclass(frozen=True)
class LockedContext:
    contract: Contract
    inventory: Inventory
    property: Property
    actor_id: UUID
    role: ContractRole
    participants: list[tuple[ContractParticipant, User]]


def lock_context(
    db: Session, contract_id: UUID, actor_id: UUID, *, owner_only: bool = False,
) -> LockedContext:
    """Квартира → договор → опись → пользователи → редакция → подписи/коды.

    Блокировка квартиры сериализует активацию разных договоров одной квартиры.
    Предварительно проверяем членство, чтобы чужой пользователь не брал lock.
    """
    if owner_only:
        require_contract_role(db, contract_id, actor_id, ContractRole.OWNER)
    require_contract_permission(db, contract_id, actor_id, ContractPermission.READ_INVENTORY)
    property_id = db.scalar(select(Contract.property_id).where(Contract.id == contract_id))
    if property_id is None:
        raise NotFoundError()
    property_ = db.get(Property, property_id, with_for_update=True, populate_existing=True)
    if property_ is None:
        raise NotFoundError()
    inventory = revisions.lock_inventory_for_action(
        db, contract_id, actor_id, ContractPermission.READ_INVENTORY,
    )
    contract = db.get(Contract, contract_id, populate_existing=True)
    participant = require_contract_permission(
        db, contract_id, actor_id, ContractPermission.READ_INVENTORY,
    )
    if owner_only:
        require_contract_role(db, contract_id, actor_id, ContractRole.OWNER)
    if contract is None or contract.property_id != property_.id:
        raise NotFoundError()
    rows = db.execute(
        select(ContractParticipant, User).join(User, User.id == ContractParticipant.user_id)
        .where(ContractParticipant.contract_id == contract_id)
        .order_by(ContractParticipant.role, ContractParticipant.user_id)
        .execution_options(populate_existing=True),
    ).all()
    return LockedContext(
        contract, inventory, property_, actor_id, participant.role,
        [(part, user) for part, user in rows],
    )


def move_in_act(db: Session, contract_id: UUID) -> Act | None:
    return db.scalar(select(Act).where(
        Act.contract_id == contract_id, Act.kind == ActKind.MOVE_IN,
    ))


def current_revision(db: Session, act_id: UUID) -> ActRevision | None:
    return db.scalar(select(ActRevision).where(
        ActRevision.act_id == act_id,
        ActRevision.state.in_([ActRevisionState.PREPARED, ActRevisionState.SIGNED]),
    ).with_for_update(of=ActRevision).execution_options(populate_existing=True))


def lock_revision(db: Session, contract_id: UUID, revision_id: UUID) -> tuple[Act, ActRevision]:
    row = db.execute(select(Act, ActRevision).join(ActRevision, ActRevision.act_id == Act.id)
        .where(Act.contract_id == contract_id, ActRevision.id == revision_id,
               Act.kind == ActKind.MOVE_IN)
        .with_for_update(of=ActRevision).execution_options(populate_existing=True)).one_or_none()
    if row is None:
        raise NotFoundError("Редакция акта не найдена")
    return row[0], row[1]


def signatures(db: Session, revision_id: UUID) -> list[ActSignature]:
    return list(db.scalars(select(ActSignature).where(ActSignature.revision_id == revision_id)
        .order_by(ActSignature.signed_at, ActSignature.id)
        .execution_options(populate_existing=True)))


def next_number(db: Session, act_id: UUID) -> int:
    return (db.scalar(select(func.max(ActRevision.revision_number)).where(
        ActRevision.act_id == act_id,
    )) or 0) + 1


def invalidate_challenges(
    db: Session, revision_id: UUID, now: datetime, *, actor_id: UUID | None = None,
) -> None:
    stmt = update(SignatureChallenge).where(
        SignatureChallenge.revision_id == revision_id,
        SignatureChallenge.consumed_at.is_(None), SignatureChallenge.invalidated_at.is_(None),
    )
    if actor_id is not None:
        stmt = stmt.where(SignatureChallenge.actor_id == actor_id)
    db.execute(stmt.values(invalidated_at=now))


def _access(actor_id: UUID, contract_id: UUID):
    return inventory_access(actor_id).where(Inventory.contract_id == contract_id)


def read_revision(
    db: Session, actor_id: UUID, contract_id: UUID, revision_id: UUID,
) -> tuple[Act, ActRevision, list[ActSignature]]:
    # Статус редакции, подписи и доступ из одного SQL-снимка.
    rows = db.execute(_access(actor_id, contract_id)
        .join(Act, Act.contract_id == Inventory.contract_id)
        .join(ActRevision, ActRevision.act_id == Act.id)
        .outerjoin(ActSignature, ActSignature.revision_id == ActRevision.id)
        .where(ActRevision.id == revision_id)
        .add_columns(Act, ActRevision, ActSignature)
        .order_by(ActSignature.signed_at, ActSignature.id)).all()
    if not rows:
        raise NotFoundError("Редакция акта не найдена")
    inventory, lifecycle, role, act, revision, _ = rows[0]
    require_access(role, lifecycle, inventory.status)
    return act, revision, [row[5] for row in rows if row[5] is not None]


def list_revisions(
    db: Session, actor_id: UUID, contract_id: UUID, limit: int, offset: int,
) -> tuple[list[tuple[Act, ActRevision, list[ActSignature]]], int]:
    require_contract_permission(db, contract_id, actor_id, ContractPermission.READ_INVENTORY)
    page = (select(ActRevision.id).join(Act, Act.id == ActRevision.act_id)
            .where(Act.contract_id == contract_id)
            .order_by(ActRevision.revision_number.desc(), ActRevision.id.desc())
            .limit(limit).offset(offset).subquery())
    count = (select(func.count(ActRevision.id)).join(Act, Act.id == ActRevision.act_id)
             .where(Act.contract_id == contract_id).correlate(None).scalar_subquery())
    rows = db.execute(_access(actor_id, contract_id)
        .join_from(Inventory, page, true(), isouter=True)
        .outerjoin(ActRevision, ActRevision.id == page.c.id)
        .outerjoin(Act, Act.id == ActRevision.act_id)
        .outerjoin(ActSignature, ActSignature.revision_id == ActRevision.id)
        .add_columns(Act, ActRevision, ActSignature, count)
        .order_by(ActRevision.revision_number.desc(), ActRevision.id.desc(),
                  ActSignature.signed_at, ActSignature.id)).all()
    if not rows:
        raise NotFoundError()
    require_access(rows[0][2], rows[0][1], rows[0][0].status)
    grouped = defaultdict(list)
    revisions_by_id = {}
    for _, _, _, act, revision, signature, _ in rows:
        if revision is not None:
            revisions_by_id[revision.id] = (act, revision)
            if signature is not None:
                grouped[revision.id].append(signature)
    return [(act, rev, grouped[rev.id]) for act, rev in revisions_by_id.values()], rows[0][6]
