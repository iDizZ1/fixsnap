from datetime import UTC, datetime

import pytest
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.modules.contracts.enums import ContractRole, ContractStatus
from app.modules.contracts.models import Contract
from app.modules.inventory.enums import ItemCondition
from app.modules.users.models import User
from app.scripts.seed_demo import (
    DEMO_CONTRACT_ID,
    DEMO_PHONES,
    DEMO_SECOND_CONTRACT_ID,
    main,
    seed_demo,
)


def test_seed_requires_confirmation() -> None:
    with pytest.raises(SystemExit) as error:
        main([])
    assert error.value.code == 2


@pytest.mark.parametrize("url", [
    "postgresql+psycopg://test:placeholder@remote.example.invalid/fixsnap",
    "postgresql+psycopg://test:placeholder@localhost/fixsnap_test",
])
def test_seed_rejects_nonlocal_target(monkeypatch, url: str) -> None:
    monkeypatch.setenv("DATABASE_URL", url)
    get_settings.cache_clear()
    try:
        with pytest.raises(SystemExit, match="Демо разрешено только"):
            main(["--confirm-local"])
    finally:
        get_settings.cache_clear()


def test_seed_is_idempotent(db_session: Session) -> None:
    assert seed_demo(db_session)
    first = db_session.get(Contract, DEMO_CONTRACT_ID)
    second = db_session.get(Contract, DEMO_SECOND_CONTRACT_ID)
    assert first.property_id == second.property_id
    assert first.lifecycle_status == second.lifecycle_status == ContractStatus.DRAFT
    assert {participant.role for participant in first.participants} == set(ContractRole)
    assert [participant.role for participant in second.participants] == [ContractRole.OWNER]
    assert first.inventory.id != second.inventory.id
    assert first.inventory.rooms[0].items[0].condition == ItemCondition.GOOD
    assert second.inventory.rooms[0].items[0].condition == ItemCondition.DAMAGED
    first.created_by.full_name = "Изменённое имя"
    db_session.flush()
    assert not seed_demo(db_session)
    assert db_session.scalar(select(func.count()).select_from(Contract)) == 2
    assert first.created_by.full_name == "Изменённое имя"


def test_seed_does_not_replace_users(db_session: Session) -> None:
    db_session.add(User(phone_e164=DEMO_PHONES[0], phone_verified_at=datetime.now(UTC)))
    db_session.flush()
    with pytest.raises(ValueError, match="Демонстрационные номера уже заняты"):
        seed_demo(db_session)
    assert db_session.scalar(select(func.count()).select_from(User)) == 1
    assert db_session.scalar(select(func.count()).select_from(Contract)) == 0


def test_seed_uses_configured_phones(db_session: Session) -> None:
    phones = ("+79165845001", "+79065234535")
    assert seed_demo(db_session, phones)
    assert set(db_session.scalars(select(User.phone_e164))) == set(phones)
    assert not seed_demo(db_session, phones)
