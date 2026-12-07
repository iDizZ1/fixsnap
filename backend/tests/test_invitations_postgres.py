from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from threading import Barrier

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.exceptions import AppError, RateLimitedError
from app.modules.contracts.enums import ContractRole, ContractStatus
from app.modules.contracts.models import Contract, ContractParticipant
from app.modules.invitations import service
from app.modules.invitations.enums import InvitationRateScope
from app.modules.invitations.models import ContractInvitation, InvitationRateLimit
from app.modules.invitations.rate_limits import consume_rate_limits
from app.modules.invitations.schemas import InvitationCredentials
from app.modules.users.models import User
from tests.test_invitations_security import invitation_settings as _invitation_settings  # noqa: F401
from tests.test_invitations_service import IP, seed


@pytest.mark.parametrize(
    ("left", "right", "outcomes"),
    [
        ("create", "create", [{"issued", "INVITATION_ALREADY_EXISTS"}]),
        ("accept", "accept", [{"accepted", "INVITATION_ALREADY_ACCEPTED"}]),
        ("accept", "revoke", [{"accepted", "INVALID_STATE"}, {"revoked", "INVALID_INVITATION"}]),
        (
            "accept", "resend",
            [{"accepted", "TENANT_ALREADY_EXISTS"}, {"issued", "INVALID_INVITATION"}],
        ),
        ("accept", "cancel", [{"accepted", "has_tenant"}, {"cancelled", "INVALID_STATE"}]),
    ],
)
def test_concurrent_contract_mutations(
    concurrent_auth_engine, invitation_settings, left, right, outcomes,
):
    engine = concurrent_auth_engine
    with Session(engine) as db:
        owner, recipient, _, contract, _ = seed(db)
        owner_id, recipient_id, contract_id = owner.id, recipient.id, contract.id
        db.commit()
        issued = None
        if left != "create":
            issued = service.issue_invitation(
                db, invitation_settings, owner, contract_id, recipient_phone=recipient.phone_e164,
            )
    ready = Barrier(2, timeout=15)

    def perform(action):
        with Session(engine) as db:
            actor = db.get(User, recipient_id if action == "accept" else owner_id)
            ready.wait()
            try:
                if action == "accept":
                    service.accept(
                        db, invitation_settings, actor,
                        InvitationCredentials(token=issued.token), IP,
                    )
                    return "accepted"
                if action == "revoke":
                    service.revoke(db, actor, contract_id, issued.id)
                    return "revoked"
                if action == "cancel":
                    contract = db.get(Contract, contract_id, with_for_update=True)
                    if any(item.role == ContractRole.TENANT for item in contract.participants):
                        return "has_tenant"
                    contract.lifecycle_status = ContractStatus.CANCELLED
                    db.commit()
                    return "cancelled"
                issue_args = (
                    {"previous_id": issued.id} if action == "resend"
                    else {"recipient_phone": "+12025550102"}
                )
                service.issue_invitation(db, invitation_settings, actor, contract_id, **issue_args)
                return "issued"
            except AppError as error:
                return error.code

    with ThreadPoolExecutor(max_workers=2) as pool:
        outcome = set(pool.map(perform, [left, right]))
    assert outcome in outcomes
    with Session(engine) as db:
        invitations = list(db.scalars(
            select(ContractInvitation).where(ContractInvitation.contract_id == contract_id),
        ))
        pending = [item for item in invitations if item.status == "PENDING"]
        assert len(pending) <= 1
        tenants = list(db.scalars(select(ContractParticipant).where(
            ContractParticipant.contract_id == contract_id,
            ContractParticipant.role == ContractRole.TENANT,
        )))
        assert len(tenants) == int("accepted" in outcome)


def test_concurrent_upsert_never_exceeds_limit(concurrent_auth_engine, invitation_settings):
    engine = concurrent_auth_engine
    ready = Barrier(8, timeout=15)
    rules = ((InvitationRateScope.REDEEM_IP, IP, 3),)
    now = datetime.now(UTC)

    def perform(_):
        with Session(engine) as db:
            ready.wait()
            try:
                consume_rate_limits(db, invitation_settings, rules, 900, now)
            except RateLimitedError:
                return False
            return True

    with ThreadPoolExecutor(max_workers=8) as pool:
        assert sum(pool.map(perform, range(8))) == 3
    with Session(engine) as db:
        assert db.scalars(select(InvitationRateLimit.requests_count)).one() == 3
