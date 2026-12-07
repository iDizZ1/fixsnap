from datetime import UTC, datetime
from uuid import uuid4

from sqlalchemy import select
from sqlalchemy.dialects import postgresql
from sqlalchemy.orm import Session

from app.db import models  # noqa: F401 - регистрация моделей
from app.modules.contracts.enums import ContractStatus
from app.modules.contracts.models import Contract
from app.modules.properties import repository
from app.modules.properties.schemas import PropertyCreate
from tests.properties.helpers import property_ids


def test_access_query_uses_correlated_exists():
    statement = repository._accessible_query(uuid4())
    sql = str(statement.compile(dialect=postgresql.dialect()))
    assert "contract_participants" in sql and "contracts.property_id = properties.id" in sql
    assert "users.deactivated_at IS NULL" in sql
    assert sql.count("EXISTS") == 2


def test_managed_and_accessible_properties(db_session: Session, property_scenario):
    s = property_scenario
    assert repository.get_managed_property(db_session, s.shared.id, s.manager.id) is s.shared
    assert repository.get_managed_property(db_session, s.shared.id, s.tenant.id) is None
    assert repository.get_accessible_property(db_session, s.shared.id, s.tenant.id) is s.shared
    assert repository.get_accessible_property(db_session, s.shared.id, s.outsider.id) is None
    assert repository.get_accessible_property(db_session, uuid4(), s.manager.id) is None
    assert repository.get_accessible_property(
        db_session, s.managed_only.id, s.manager.id,
    ) is s.managed_only
    assert repository.get_accessible_property(db_session, s.managed_only.id, s.tenant.id) is None


def test_accessible_list_has_no_duplicates_or_foreign_cards(db_session, property_scenario):
    s = property_scenario
    items, total = repository.list_accessible_properties(
        db_session, s.tenant.id, limit=20, offset=0,
    )
    assert total == 1 and property_ids(items) == {s.shared.id}
    items, total = repository.list_accessible_properties(
        db_session, s.manager.id, limit=20, offset=0,
    )
    assert total == 2 and property_ids(items) == {s.shared.id, s.managed_only.id}
    items, total = repository.list_accessible_properties(
        db_session, s.outsider.id, limit=20, offset=0,
    )
    assert total == 1 and property_ids(items) == {s.foreign.id}


def test_pagination_is_stable_even_when_timestamps_match(db_session, property_scenario):
    s = property_scenario
    s.shared.created_at = s.managed_only.created_at = datetime(2026, 1, 1, tzinfo=UTC)
    db_session.flush()
    pages = [repository.list_accessible_properties(db_session, s.manager.id, limit=1, offset=i)
             for i in range(3)]
    assert [total for _, total in pages] == [2, 2, 2]
    assert [page[0].id for page, _ in pages[:2]] == sorted(
        [s.shared.id, s.managed_only.id], reverse=True,
    )
    assert pages[2][0] == []


def test_inactive_accounts_cannot_read_or_manage(db_session, property_scenario):
    s = property_scenario
    s.manager.deactivated_at = datetime.now(UTC)
    s.tenant.deactivated_at = datetime.now(UTC)
    db_session.flush()
    assert repository.get_managed_property(db_session, s.shared.id, s.manager.id) is None
    for actor in (s.manager, s.tenant):
        assert repository.get_accessible_property(db_session, s.shared.id, actor.id) is None
        assert repository.list_accessible_properties(
            db_session, actor.id, limit=20, offset=0,
        ) == ([], 0)


def test_repository_does_not_commit(db_session, property_scenario):
    actor_id = property_scenario.manager.id
    property_ = repository.create_property(db_session, actor_id, PropertyCreate(
        city="Казань", address_line="Новая, 1", timezone="Europe/Moscow",
    ))
    db_session.flush()
    property_id = property_.id
    db_session.rollback()
    assert repository.get_accessible_property(db_session, property_id, actor_id) is None


def test_archived_contract_keeps_access_to_card(db_session, property_scenario):
    s = property_scenario
    for contract in db_session.scalars(select(Contract).where(Contract.property_id == s.shared.id)):
        contract.lifecycle_status = ContractStatus.ARCHIVED
        contract.archived_at = datetime.now(UTC)
    db_session.flush()
    assert repository.get_accessible_property(db_session, s.shared.id, s.tenant.id) is s.shared
