from types import SimpleNamespace
from uuid import uuid4

import pytest
from pydantic import ValidationError

from app.modules.checkout import schemas
from app.modules.checkout.settlement import calculate_deposit_refund


@pytest.mark.parametrize("value", [True, -1, 0.01, "100", 2**63])
def test_money(value):
    with pytest.raises(ValidationError):
        schemas.Proposal(expected_version=1, classification="DAMAGE",
                         deduction_minor=value, comment="Скол")


@pytest.mark.parametrize("deposit", [0, 50, 150])
def test_settlement(deposit):
    rows = [SimpleNamespace(state=s, owner_position=dict(deduction_minor=100),
                            tenant_position=None)
            for s in ("AGREED", "DISAGREEMENT", "SUPERSEDED", "DISPUTED")]
    value = calculate_deposit_refund(deposit, rows)
    assert value["owner_claim_minor"] == 300
    assert value["disputed_claim_minor"] == value["pending_claim_minor"] == 100
    assert value["refund_minor"] == max(0, deposit - 100)
    assert value["agreed_excess_minor"] == max(0, 100 - deposit)


def test_no_counter_on_agreement():
    with pytest.raises(ValidationError):
        schemas.Response(expected_version=3, proposal_event_id=uuid4(),
                         decision="AGREE", proposed_minor=0)
