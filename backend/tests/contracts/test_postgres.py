"""Реальные коммиты и конкурентные операции в отдельных соединениях PostgreSQL."""

from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import pytest
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.core.exceptions import AppError
from app.modules.contracts import service
from app.modules.contracts.enums import ContractRole, ContractStatus
from app.modules.contracts.models import Contract, ContractParticipant
from app.modules.contracts.schemas import ContractCreate
from app.modules.inventory.models import Inventory
from app.modules.invitations import service as invitation_service
from app.modules.invitations.config import InvitationSettings
from app.modules.invitations.enums import InvitationStatus
from app.modules.invitations.models import ContractInvitation
from app.modules.invitations.schemas import InvitationCredentials
from app.modules.users.models import User
from tests.contracts.helpers import make_contract, make_property, make_user


def test_create_commit_visible_in_another_connection(concurrent_auth_engine):
    with Session(concurrent_auth_engine) as writer:
        owner = make_user(writer, "+79990000221")
        property_ = make_property(writer, owner)
        owner_id, property_id = owner.id, property_.id
        writer.commit()
        created = service.create_contract_draft(writer, owner, property_id, ContractCreate())
        with Session(concurrent_auth_engine) as reader:
            contract = reader.get(Contract, created.contract_id)
            participant = reader.scalar(select(ContractParticipant).where(
                ContractParticipant.contract_id == contract.id,
            ))
            inventory = reader.get(Inventory, created.inventory_id)
            assert contract.property_id == property_id
            assert participant.user_id == owner_id and participant.role == ContractRole.OWNER
            assert inventory.contract_id == contract.id and inventory.revision == 1


@pytest.mark.parametrize("preferred_winner", ["cancel", "accept"])
def test_cancel_and_accept_are_serialized(concurrent_auth_engine, preferred_winner):
    engine = concurrent_auth_engine
    settings = InvitationSettings(code_hmac_secret="c" * 32, rate_limit_secret="r" * 32)
    with Session(engine) as db:
        owner = make_user(db, "+79161234601")
        tenant = make_user(db, "+79161234602")
        property_ = make_property(db, owner)
        contract = make_contract(db, property_, owner)
        owner_id, tenant_id, contract_id = owner.id, tenant.id, contract.id
        db.commit()
        issued = invitation_service.issue_invitation(
            db, settings, owner, contract_id, recipient_phone=tenant.phone_e164,
        )
    # Предпочтительный победитель захватывает корневую блокировку заранее.
    # Барьер запускает второй запрос до освобождения блокировки первым.
    ready = Barrier(2, timeout=15)

    def perform(action):
        with Session(engine) as db:
            db.execute(text("SET LOCAL lock_timeout = '10s'"))
            actor = db.get(User, tenant_id if action == "accept" else owner_id)
            if action == preferred_winner:
                db.get(Contract, contract_id, with_for_update=True)
            ready.wait()
            try:
                if action == "cancel":
                    service.cancel_contract_draft(db, actor, contract_id)
                    return "cancelled"
                invitation_service.accept(
                    db, settings, actor, InvitationCredentials(token=issued.token), "192.0.2.1",
                )
                return "accepted"
            except AppError as error:
                return error.code

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(perform, ["cancel", "accept"]))
    with Session(engine) as db:
        contract = db.get(Contract, contract_id)
        invitation = db.get(ContractInvitation, issued.id)
        tenant = db.scalar(select(ContractParticipant).where(
            ContractParticipant.contract_id == contract_id,
            ContractParticipant.role == ContractRole.TENANT,
        ))
        if preferred_winner == "cancel":
            assert results == ["cancelled", "INVALID_INVITATION"]
            assert contract.lifecycle_status == ContractStatus.CANCELLED
            assert invitation.status == InvitationStatus.REVOKED
            assert tenant is None
        else:
            assert results == ["INVALID_STATE", "accepted"]
            assert contract.lifecycle_status == ContractStatus.DRAFT
            assert invitation.status == InvitationStatus.ACCEPTED
            assert tenant.user_id == tenant_id
