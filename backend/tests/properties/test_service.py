from datetime import UTC, datetime
from decimal import Decimal

import pytest
from sqlalchemy import event, func, select
from sqlalchemy.exc import IntegrityError

from app.modules.auth.errors import AuthError
from app.modules.contracts.enums import ContractRole, ContractStatus
from app.modules.contracts.models import Contract, ContractParticipant
from app.modules.inventory.enums import InventoryStatus
from app.modules.inventory.models import Inventory
from app.modules.properties import service
from app.modules.properties.models import Property
from app.modules.properties.schemas import PropertyCreate
from tests.properties.helpers import make_user


def create_data() -> PropertyCreate:
    return PropertyCreate(
        city="Москва", address_line="Тестовая, 10", timezone="Europe/Moscow",
        area_m2=Decimal("45.50"), residential_room_count=2,
    )


def _counts(db) -> tuple[int, ...]:
    return tuple(db.scalar(select(func.count()).select_from(model)) for model in (
        Property, Contract, ContractParticipant, Inventory,
    ))


def test_create_property_creates_exactly_one_complete_draft(db_session):
    actor = make_user(db_session, "+79990000111")
    db_session.commit()
    result = service.create_property_with_contract(db_session, actor, create_data())
    assert _counts(db_session) == (1, 1, 1, 1)
    property_ = db_session.get(Property, result.property_id)
    contract = db_session.get(Contract, result.contract_id)
    participant = db_session.scalar(select(ContractParticipant))
    inventory = db_session.get(Inventory, result.inventory_id)
    assert property_.manager_user_id == actor.id
    assert property_.area_m2 == Decimal("45.50")
    assert result.property.id == property_.id and result.property.can_edit is True
    assert result.property.created_at == property_.created_at
    assert contract.property_id == property_.id and contract.created_by_user_id == actor.id
    assert contract.lifecycle_status == ContractStatus.DRAFT
    assert contract.starts_on is None and contract.ends_on is None
    assert contract.deposit_minor is None and contract.currency == "RUB"
    assert participant.contract_id == contract.id and participant.user_id == actor.id
    assert participant.role == ContractRole.OWNER
    assert inventory.contract_id == contract.id and inventory.status == InventoryStatus.DRAFT
    assert inventory.revision == result.inventory_revision == 1
    assert inventory.locked_at is None and inventory.rooms == []


@pytest.mark.parametrize(("model", "field", "invalid"), [
    (Contract, "deposit_minor", -1),
    (ContractParticipant, "role", None),
    (Inventory, "revision", 0),
])
def test_create_rolls_back_every_record_when_related_insert_fails(
    db_session, model, field, invalid,
):
    actor = make_user(db_session, "+79990000112")
    actor_id = actor.id
    db_session.commit()

    def corrupt_related_row(session, _flush_context, _instances):
        for row in session.new:
            if isinstance(row, model):
                setattr(row, field, invalid)

    event.listen(db_session, "before_flush", corrupt_related_row)
    try:
        with pytest.raises(IntegrityError):
            service.create_property_with_contract(db_session, actor, create_data())
    finally:
        event.remove(db_session, "before_flush", corrupt_related_row)

    # Сессия пригодна для повторного запроса; не осталось частично созданных данных.
    assert _counts(db_session) == (0, 0, 0, 0)
    assert actor.id == actor_id
    service.create_property_with_contract(db_session, actor, create_data())
    assert _counts(db_session) == (1, 1, 1, 1)


def test_inactive_actor_cannot_create_property(db_session):
    actor = make_user(db_session, "+79990000113")
    actor.deactivated_at = datetime.now(UTC)
    db_session.commit()
    with pytest.raises(AuthError) as rejected:
        service.create_property_with_contract(db_session, actor, create_data())
    assert rejected.value.code == "UNAUTHORIZED"
    assert _counts(db_session) == (0, 0, 0, 0)
