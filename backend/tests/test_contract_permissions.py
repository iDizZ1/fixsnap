from unittest.mock import Mock
from uuid import uuid4

import pytest
from sqlalchemy.orm import Session

from app.core.exceptions import NotFoundError, PermissionDeniedError
from app.db import models  # noqa: F401 - регистрация моделей
from app.modules.contracts.enums import ContractRole
from app.modules.contracts.models import ContractParticipant
from app.modules.contracts.permissions import (
    get_contract_participant,
    require_contract_member,
    require_contract_role,
)


@pytest.mark.parametrize("role", list(ContractRole))
def test_member_and_role_return_participant(role: ContractRole) -> None:
    contract_id, actor_id = uuid4(), uuid4()
    participant = ContractParticipant(contract_id=contract_id, user_id=actor_id, role=role)
    db = Mock(spec=Session)
    db.scalar.return_value = participant
    assert get_contract_participant(db, contract_id, actor_id) is participant
    assert require_contract_member(db, contract_id, actor_id) is participant
    assert require_contract_role(db, contract_id, actor_id, role) is participant
    db.commit.assert_not_called()
    db.rollback.assert_not_called()


def test_missing_member_is_not_found() -> None:
    db = Mock(spec=Session)
    db.scalar.return_value = None
    contract_id, actor_id = uuid4(), uuid4()
    assert get_contract_participant(db, contract_id, actor_id) is None
    with pytest.raises(NotFoundError, match="Договор не найден"):
        require_contract_member(db, contract_id, actor_id)
    with pytest.raises(NotFoundError, match="Договор не найден"):
        require_contract_role(db, contract_id, actor_id, ContractRole.OWNER)
    db.commit.assert_not_called()
    db.rollback.assert_not_called()


def test_member_with_wrong_role_is_forbidden() -> None:
    db = Mock(spec=Session)
    db.scalar.return_value = ContractParticipant(role=ContractRole.TENANT)
    with pytest.raises(PermissionDeniedError):
        require_contract_role(db, uuid4(), uuid4(), ContractRole.OWNER)
    db.commit.assert_not_called()
    db.rollback.assert_not_called()
