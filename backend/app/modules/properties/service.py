"""Бизнес-операции с карточкой квартиры и транзакция первого договора."""

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.exceptions import NotFoundError, PermissionDeniedError
from app.modules.auth.errors import AuthError
from app.modules.contracts.enums import ContractRole, ContractStatus
from app.modules.contracts.models import Contract, ContractParticipant
from app.modules.inventory.enums import InventoryStatus
from app.modules.inventory.models import Inventory
from app.modules.properties import repository
from app.modules.properties.models import Property
from app.modules.properties.schemas import (
    PropertyCreate,
    PropertyCreated,
    PropertyDetails,
    PropertyList,
    PropertySummary,
    PropertyUpdate,
)
from app.modules.users.models import User


def _require_active_actor(db: Session, actor_id: UUID) -> None:
    # До фиксации записи не даём параллельно деактивировать аккаунт.
    active_id = db.scalar(
        select(User.id).where(User.id == actor_id, User.deactivated_at.is_(None))
        .with_for_update(read=True, of=User),
    )
    if active_id is None:
        raise AuthError("UNAUTHORIZED")


def _summary(property_: Property, actor_id: UUID) -> PropertySummary:
    return PropertySummary(
        id=property_.id,
        city=property_.city,
        address_line=property_.address_line,
        timezone=property_.timezone,
        area_m2=property_.area_m2,
        residential_room_count=property_.residential_room_count,
        can_edit=property_.manager_user_id == actor_id,
    )


def _details(property_: Property, actor_id: UUID) -> PropertyDetails:
    return PropertyDetails(
        **_summary(property_, actor_id).model_dump(),
        created_at=property_.created_at,
        updated_at=property_.updated_at,
    )


def create_property_with_contract(
    db: Session, actor: User, data: PropertyCreate,
) -> PropertyCreated:
    """Создаёт карточку, первый договор, OWNER и пустую опись одной транзакцией."""
    actor_id = actor.id
    try:
        _require_active_actor(db, actor_id)
        property_ = repository.create_property(db, actor_id, data)
        contract = Contract(
            property=property_, created_by_user_id=actor_id, lifecycle_status=ContractStatus.DRAFT,
        )
        participant = ContractParticipant(
            contract=contract, user_id=actor_id, role=ContractRole.OWNER,
        )
        inventory = Inventory(contract=contract, status=InventoryStatus.DRAFT, revision=1)
        db.add_all([contract, participant, inventory])
        db.flush()
        # Возвращаем значения из БД, включая точность NUMERIC и серверные даты.
        db.refresh(property_)
        result = PropertyCreated(
            property_id=property_.id,
            contract_id=contract.id,
            inventory_id=inventory.id,
            inventory_revision=inventory.revision,
            property=_details(property_, actor_id),
        )
        db.commit()
    except Exception:
        db.rollback()
        raise
    return result


def get_property(db: Session, actor: User, property_id: UUID) -> PropertyDetails:
    actor_id = actor.id
    property_ = repository.get_accessible_property(db, property_id, actor_id)
    if property_ is None:
        raise NotFoundError("Квартира не найдена")
    return _details(property_, actor_id)


def list_properties(
    db: Session, actor: User, *, limit: int = 20, offset: int = 0,
) -> PropertyList:
    actor_id = actor.id
    items, total = repository.list_accessible_properties(db, actor_id, limit=limit, offset=offset)
    return PropertyList(
        items=[_summary(item, actor_id) for item in items], total=total, limit=limit, offset=offset,
    )


def update_property(
    db: Session, actor: User, property_id: UUID, data: PropertyUpdate,
) -> PropertyDetails:
    """Менять карточку может только её управляющий, независимо от договорной роли."""
    actor_id = actor.id
    try:
        # Сначала проверяем доступ, чтобы посторонний не мог блокировать чужую запись.
        property_ = repository.get_accessible_property(db, property_id, actor_id)
        if property_ is None:
            raise NotFoundError("Квартира не найдена")
        if property_.manager_user_id != actor_id:
            raise PermissionDeniedError()

        # Повторно проверяем управление под блокировкой. Не блокируем договоры и описи.
        property_ = repository.get_managed_property(db, property_id, actor_id, lock=True)
        if property_ is None:
            raise NotFoundError("Квартира не найдена")
        _require_active_actor(db, actor_id)
        for field, value in data.model_dump(exclude_unset=True).items():
            setattr(property_, field, value)
        db.flush()
        db.refresh(property_)
        result = _details(property_, actor_id)
        db.commit()
    except Exception:
        db.rollback()
        raise
    return result
