"""Проверки реальных коммитов без внешней транзакции db_session."""

import pytest
from sqlalchemy import event, func, select
from sqlalchemy.orm import Session

from app.modules.contracts.enums import ContractRole
from app.modules.contracts.models import Contract, ContractParticipant
from app.modules.inventory.models import Inventory
from app.modules.properties import service
from app.modules.properties.models import Property
from app.modules.properties.schemas import PropertyCreate
from app.modules.users.models import User
from tests.properties.helpers import make_user


def test_create_commit_visible_to_independent_connection(concurrent_auth_engine):
    with Session(concurrent_auth_engine) as writer:
        actor = make_user(writer, "+79990000131")
        actor_id = actor.id
        writer.commit()
        created = service.create_property_with_contract(writer, actor, PropertyCreate(
            city="Москва", address_line="Тестовая, 1", timezone="Europe/Moscow",
        ))
        # Читатель использует отдельное подключение и видит только committed-данные.
        with Session(concurrent_auth_engine) as reader:
            property_ = reader.get(Property, created.property_id)
            contract = reader.get(Contract, created.contract_id)
            participant = reader.scalar(select(ContractParticipant).where(
                ContractParticipant.contract_id == created.contract_id,
            ))
            inventory = reader.get(Inventory, created.inventory_id)
            assert property_.manager_user_id == actor_id
            assert contract.property_id == property_.id
            assert participant.user_id == actor_id and participant.role == ContractRole.OWNER
            assert inventory.contract_id == contract.id and inventory.revision == 1


def test_failure_after_flush_is_not_visible_to_independent_connection(concurrent_auth_engine):
    with Session(concurrent_auth_engine) as writer:
        actor = make_user(writer, "+79990000132")
        actor_id = actor.id
        writer.commit()

        def fail_after_flush(*args):
            raise RuntimeError("Тестовая ошибка после INSERT")

        event.listen(writer, "after_flush_postexec", fail_after_flush)
        try:
            with pytest.raises(RuntimeError, match="Тестовая ошибка после INSERT"):
                service.create_property_with_contract(writer, actor, PropertyCreate(
                    city="Москва", address_line="Тестовая, 2", timezone="Europe/Moscow",
                ))
        finally:
            event.remove(writer, "after_flush_postexec", fail_after_flush)

        with Session(concurrent_auth_engine) as reader:
            for model in (Property, Contract, ContractParticipant, Inventory):
                assert reader.scalar(select(func.count()).select_from(model)) == 0
            assert reader.get(User, actor_id) is not None
