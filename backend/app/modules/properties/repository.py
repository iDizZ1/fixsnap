"""Запросы к карточкам квартир. Репозиторий не фиксирует транзакции."""

from uuid import UUID

from sqlalchemy import Select, func, or_, select
from sqlalchemy.orm import Session

from app.modules.contracts.models import Contract, ContractParticipant
from app.modules.properties.models import Property
from app.modules.properties.schemas import PropertyCreate
from app.modules.users.models import User


def _active_actor(actor_id: UUID):
    return select(User.id).where(User.id == actor_id, User.deactivated_at.is_(None)).exists()


def _managed_query(actor_id: UUID) -> Select[tuple[Property]]:
    return select(Property).where(Property.manager_user_id == actor_id, _active_actor(actor_id))


def _accessible_query(actor_id: UUID) -> Select[tuple[Property]]:
    # EXISTS не размножает квартиру, если пользователь участвует в нескольких договорах.
    membership = (
        select(ContractParticipant.id)
        .join(Contract, Contract.id == ContractParticipant.contract_id)
        .where(Contract.property_id == Property.id, ContractParticipant.user_id == actor_id)
        .correlate(Property)
        .exists()
    )
    return select(Property).where(
        _active_actor(actor_id), or_(Property.manager_user_id == actor_id, membership),
    )


def get_managed_property(
    db: Session, property_id: UUID, actor_id: UUID, *, lock: bool = False,
) -> Property | None:
    """Право управления карточкой не заменяет проверку роли в договоре."""
    statement = _managed_query(actor_id).where(Property.id == property_id)
    if lock:
        statement = statement.with_for_update(of=Property)
    return db.scalar(statement.execution_options(populate_existing=True))


def get_accessible_property(db: Session, property_id: UUID, actor_id: UUID) -> Property | None:
    """Возвращает только карточку, доступную управляющему или участнику договора."""
    return db.scalar(
        _accessible_query(actor_id).where(Property.id == property_id)
        .execution_options(populate_existing=True),
    )


def list_accessible_properties(
    db: Session, actor_id: UUID, *, limit: int, offset: int,
) -> tuple[list[Property], int]:
    statement = _accessible_query(actor_id)
    total = db.scalar(select(func.count()).select_from(statement.subquery())) or 0
    items = list(db.scalars(
        statement.order_by(Property.created_at.desc(), Property.id.desc())
        .limit(limit).offset(offset).execution_options(populate_existing=True),
    ))
    return items, total


def create_property(db: Session, actor_id: UUID, data: PropertyCreate) -> Property:
    """Создаёт объект в текущей транзакции; связанный договор создаёт сервис."""
    property_ = Property(manager_user_id=actor_id, **data.model_dump())
    db.add(property_)
    return property_
