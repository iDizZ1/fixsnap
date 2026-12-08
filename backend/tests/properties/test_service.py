from datetime import UTC, datetime
from decimal import Decimal
from uuid import uuid4

import pytest
from sqlalchemy import event, func, select
from sqlalchemy.exc import IntegrityError

from app.core.exceptions import NotFoundError, PermissionDeniedError
from app.modules.auth.errors import AuthError
from app.modules.contracts.enums import ContractRole, ContractStatus
from app.modules.contracts.models import Contract, ContractParticipant
from app.modules.inventory.enums import InventoryStatus
from app.modules.inventory.models import Inventory
from app.modules.properties import service
from app.modules.properties.models import Property
from app.modules.properties.schemas import PropertyCreate, PropertyUpdate
from tests.properties.helpers import add_contract, make_user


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


def test_read_and_list_expose_only_property_data(db_session, property_scenario):
    s = property_scenario
    card = service.get_property(db_session, s.tenant, s.shared.id)
    assert card.id == s.shared.id and not card.can_edit
    assert {"contracts", "participants", "manager_user_id", "phone_e164"}.isdisjoint(
        card.model_dump(),
    )
    page = service.list_properties(db_session, s.tenant)
    assert page.total == 1 and len(page.items) == 1 and page.items[0].id == s.shared.id
    assert not page.items[0].can_edit
    assert service.get_property(db_session, s.manager, s.managed_only.id).can_edit
    with pytest.raises(NotFoundError):
        service.get_property(db_session, s.outsider, s.shared.id)


def test_manager_can_patch_without_membership_and_clear_optional_fields(
    db_session, property_scenario,
):
    s = property_scenario
    before = service.get_property(db_session, s.manager, s.managed_only.id)
    counts = _counts(db_session)
    saved = service.update_property(db_session, s.manager, s.managed_only.id, PropertyUpdate(
        city=" Казань ", area_m2=None, residential_room_count=0,
    ))
    assert saved.city == "Казань" and saved.address_line == before.address_line
    assert saved.area_m2 is None and saved.residential_room_count == 0
    assert saved.timezone == before.timezone and saved.created_at == before.created_at
    assert saved.can_edit
    assert _counts(db_session) == counts
    assert service.get_property(db_session, s.manager, saved.id) == saved
    assert service.update_property(db_session, s.manager, saved.id, PropertyUpdate()) == saved


def test_contract_owner_without_management_rights_cannot_patch(db_session, property_scenario):
    s = property_scenario
    # OWNER конкретной аренды не получает право управления самой квартирой.
    add_contract(db_session, s.managed_only, s.outsider)
    db_session.commit()
    assert not service.get_property(db_session, s.outsider, s.managed_only.id).can_edit
    with pytest.raises(PermissionDeniedError):
        service.update_property(db_session, s.outsider, s.managed_only.id, PropertyUpdate(
            city="Казань",
        ))
    assert service.get_property(db_session, s.manager, s.managed_only.id).city == "Москва"


def test_rejected_updates_preserve_data_and_do_not_lock_foreign_property(
    db_session, property_scenario, monkeypatch,
):
    s = property_scenario
    before = service.get_property(db_session, s.manager, s.shared.id)
    property_id, missing_id = s.shared.id, uuid4()

    def unexpected_lock(*args, **kwargs):
        pytest.fail("Запись квартиры заблокирована до проверки полномочий")

    monkeypatch.setattr(service.repository, "get_managed_property", unexpected_lock)
    for actor, target, error in (
        (s.tenant, property_id, PermissionDeniedError),
        (s.outsider, property_id, NotFoundError),
        (s.manager, missing_id, NotFoundError),
    ):
        with pytest.raises(error):
            service.update_property(db_session, actor, target, PropertyUpdate(city="Казань"))
    assert service.get_property(db_session, s.manager, property_id) == before


def test_update_rolls_back_changes_on_flush_failure(db_session, property_scenario):
    s = property_scenario
    before = service.get_property(db_session, s.manager, s.shared.id)

    def corrupt_update(session, _flush_context, _instances):
        for row in session.dirty:
            if isinstance(row, Property):
                row.area_m2 = Decimal("-1")

    event.listen(db_session, "before_flush", corrupt_update)
    try:
        with pytest.raises(IntegrityError):
            service.update_property(db_session, s.manager, s.shared.id, PropertyUpdate(
                city="Казань",
            ))
    finally:
        event.remove(db_session, "before_flush", corrupt_update)
    assert service.get_property(db_session, s.manager, s.shared.id) == before
