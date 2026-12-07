from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import event, select
from sqlalchemy.orm import Session

from app.core.exceptions import (
    BusinessValidationError,
    InvalidStateError,
    NotFoundError,
    PermissionDeniedError,
    RateLimitedError,
    ServiceUnavailableError,
)
from app.modules.contracts.enums import ContractRole, ContractStatus
from app.modules.contracts.models import Contract, ContractParticipant
from app.modules.invitations import service
from app.modules.invitations.enums import InvitationStatus
from app.modules.invitations.exceptions import (
    InvalidInvitationError,
    InvitationAlreadyAcceptedError,
    InvitationAlreadyExistsError,
    InvitationExpiredError,
    TenantAlreadyExistsError,
)
from app.modules.invitations.models import ContractInvitation
from app.modules.invitations.schemas import InvitationCredentials
from app.modules.properties.models import Property
from app.modules.users.models import User
from tests.test_invitations_security import invitation_settings as _invitation_settings  # noqa: F401

IP = "192.0.2.1"


def seed(db):
    now = datetime.now(UTC)
    owner = User(phone_e164="+12025550101", phone_verified_at=now)
    recipient = User(phone_e164="+12025550102", phone_verified_at=now)
    other = User(phone_e164="+12025550103", phone_verified_at=now)
    apartment = Property(
        manager=owner, city="Москва", address_line="Тестовый адрес", timezone="Europe/Moscow",
    )
    contract = Contract(property=apartment, created_by=owner)
    another = Contract(property=apartment, created_by=owner)
    db.add_all([
        recipient, other,
        ContractParticipant(contract=contract, user=owner, role=ContractRole.OWNER),
        ContractParticipant(contract=another, user=owner, role=ContractRole.OWNER),
    ])
    db.flush()
    return owner, recipient, other, contract, another


@pytest.fixture(name="scenario")
def scenario(concurrent_auth_engine):
    with Session(concurrent_auth_engine, expire_on_commit=False) as db:
        records = seed(db)
        db.commit()
        yield db, *records


def test_issue_permissions_and_contract_state(scenario, invitation_settings):
    db, owner, recipient, other, contract, another = scenario
    with pytest.raises(NotFoundError):
        service.get_details(db, other, contract.id, contract.id)
    db.add(ContractParticipant(contract=another, user=other, role=ContractRole.TENANT))
    db.commit()

    def issue(actor, phone, current=contract):
        return service.issue_invitation(
            db, invitation_settings, actor, current.id, recipient_phone=phone,
        )

    with pytest.raises(PermissionDeniedError):
        issue(other, recipient.phone_e164, another)
    with pytest.raises(TenantAlreadyExistsError):
        issue(owner, recipient.phone_e164, another)
    with pytest.raises(BusinessValidationError):
        issue(owner, owner.phone_e164)
    with pytest.raises(BusinessValidationError):
        issue(owner, "5551234")
    # Получатель приглашения может ещё не иметь аккаунта.
    result = issue(owner, "+1 (202) 555-0104")
    stored = db.get(ContractInvitation, result.id)
    assert stored.token_hash != result.token.encode()
    assert stored.code_hmac != result.code.encode()
    assert result.expires_at - result.created_at == timedelta(hours=72)
    with pytest.raises(InvitationAlreadyExistsError):
        issue(owner, recipient.phone_e164)
    assert service.list_invitations(db, owner, another.id, 1, 0).total == 0
    with pytest.raises(NotFoundError):
        service.get_details(db, owner, another.id, result.id)
    contract.lifecycle_status = ContractStatus.CANCELLED
    db.commit()
    with pytest.raises(InvalidStateError):
        issue(owner, recipient.phone_e164)


@pytest.mark.parametrize("key", ["token", "code"])
def test_accept_is_atomic_and_bound_to_recipient(scenario, invitation_settings, key):
    db, owner, recipient, other, contract, another = scenario
    issued = service.issue_invitation(
        db, invitation_settings, owner, contract.id, recipient_phone=recipient.phone_e164,
    )
    credentials = InvitationCredentials(**{key: getattr(issued, key)})
    with pytest.raises(InvalidInvitationError):
        service.preview(db, invitation_settings, other, credentials, IP)
    preview = service.preview(db, invitation_settings, recipient, credentials, IP)
    assert preview.model_dump() == {
        "invitation_id": issued.id, "city": "Москва", "expires_at": issued.expires_at,
    }
    assert len(contract.participants) == 1
    accepted = service.accept(db, invitation_settings, recipient, credentials, IP)
    assert accepted.contract_id == contract.id
    assert accepted.property_id == contract.property_id
    assert contract.lifecycle_status is ContractStatus.DRAFT
    assert len(another.participants) == 1
    opposite = {"code": issued.code} if key == "token" else {"token": issued.token}
    with pytest.raises(InvitationAlreadyAcceptedError):
        service.accept(db, invitation_settings, recipient, InvitationCredentials(**opposite), IP)
    roles = dict(db.execute(select(ContractParticipant.user_id, ContractParticipant.role).where(
        ContractParticipant.contract_id == contract.id,
    )).all())
    assert roles == {owner.id: ContractRole.OWNER, recipient.id: ContractRole.TENANT}


def test_resend_expired_and_revoke(scenario, invitation_settings, monkeypatch):
    db, owner, recipient, other, contract, _ = scenario
    issued = service.issue_invitation(
        db, invitation_settings, owner, contract.id, recipient_phone=recipient.phone_e164,
    )

    class Clock:
        @staticmethod
        def now(tz):
            return issued.expires_at

    monkeypatch.setattr(service, "datetime", Clock)
    credentials = InvitationCredentials(token=issued.token)
    with pytest.raises(InvalidInvitationError):
        service.preview(db, invitation_settings, other, credentials, IP)
    with pytest.raises(InvitationExpiredError):
        service.preview(db, invitation_settings, recipient, credentials, IP)
    assert service.get_details(db, owner, contract.id, issued.id).status == InvitationStatus.EXPIRED
    assert db.get(ContractInvitation, issued.id).status == InvitationStatus.PENDING
    fresh = service.issue_invitation(
        db, invitation_settings, owner, contract.id, previous_id=issued.id,
    )
    assert (fresh.id, fresh.code, fresh.token) != (issued.id, issued.code, issued.token)
    assert len(service.list_invitations(db, owner, contract.id, 1, 1).items) == 1
    assert service.revoke(db, owner, contract.id, fresh.id).status == InvitationStatus.REVOKED
    with pytest.raises(InvalidInvitationError):
        service.accept(
            db, invitation_settings, recipient, InvitationCredentials(code=fresh.code), IP,
        )


@pytest.fixture(name="fixed_invitation_clock")
def fixed_invitation_clock(monkeypatch):
    class FixedClock:
        @staticmethod
        def now(tz):
            return datetime(2026, 1, 1, tzinfo=UTC)

    monkeypatch.setattr(service, "datetime", FixedClock)


@pytest.mark.usefixtures("fixed_invitation_clock")
def test_preview_and_accept_share_persistent_limit(scenario, invitation_settings):
    db, _, recipient, _, _, _ = scenario
    settings = invitation_settings.model_copy(update={"redeem_user_limit": 1})
    unknown = InvitationCredentials(code="000000")
    with pytest.raises(InvalidInvitationError):
        service.preview(db, settings, recipient, unknown, IP)
    db.rollback()
    with pytest.raises(RateLimitedError) as limited:
        service.accept(db, settings, recipient, unknown, IP)
    assert limited.value.headers["Retry-After"] == "900"


@pytest.mark.parametrize(
    ("generator", "field", "original", "replacement"),
    [
        ("generate_token", "token", "a" * 43, "b" * 43),
        ("generate_code", "code", "000042", "000043"),
    ],
)
def test_secret_collision_retries_and_failed_resend_rolls_back(
    scenario, invitation_settings, monkeypatch, generator, field, original, replacement,
):
    db, owner, recipient, _, contract, another = scenario
    values = iter([original, original, replacement])
    monkeypatch.setattr(service, generator, lambda: next(values))
    first = service.issue_invitation(
        db, invitation_settings, owner, contract.id, recipient_phone=recipient.phone_e164,
    )
    second = service.issue_invitation(
        db, invitation_settings, owner, another.id, recipient_phone=recipient.phone_e164,
    )
    assert getattr(second, field) == replacement
    monkeypatch.setattr(service, generator, lambda: getattr(first, field))
    with pytest.raises(ServiceUnavailableError):
        service.issue_invitation(
            db, invitation_settings, owner, contract.id, previous_id=first.id,
        )
    assert db.get(ContractInvitation, first.id).status == InvitationStatus.PENDING


def test_expiration_maintenance_closes_only_due_invitations(scenario, invitation_settings):
    db, owner, recipient, _, contract, _ = scenario
    issued = service.issue_invitation(
        db, invitation_settings, owner, contract.id, recipient_phone=recipient.phone_e164,
    )
    assert service.expire_invitations(db, issued.expires_at - timedelta(microseconds=1)) == 0
    assert service.expire_invitations(db, issued.expires_at) == 1
    assert service.expire_invitations(db, issued.expires_at) == 0


@pytest.mark.usefixtures("fixed_invitation_clock")
def test_accept_rolls_back_if_participant_insert_fails(scenario, invitation_settings):
    db, owner, recipient, _, contract, _ = scenario
    issued = service.issue_invitation(
        db, invitation_settings, owner, contract.id, recipient_phone=recipient.phone_e164,
    )
    settings = invitation_settings.model_copy(update={"redeem_user_limit": 1})
    credentials = InvitationCredentials(token=issued.token)

    def fail_insert(session, _context, _instances):
        if any(isinstance(item, ContractParticipant) for item in session.new):
            raise RuntimeError("Тестовый сбой записи участника")

    event.listen(db, "before_flush", fail_insert)
    try:
        with pytest.raises(RuntimeError, match="Тестовый сбой записи"):
            service.accept(db, settings, recipient, credentials, IP)
    finally:
        event.remove(db, "before_flush", fail_insert)
    assert db.get(ContractInvitation, issued.id).status == InvitationStatus.PENDING
    assert {item.role for item in contract.participants} == {ContractRole.OWNER}
    with pytest.raises(RateLimitedError):
        service.accept(db, settings, recipient, credentials, IP)


def test_revoke_rejects_outsider_before_locking(scenario, invitation_settings, monkeypatch):
    db, owner, recipient, other, contract, _ = scenario
    issued = service.issue_invitation(
        db, invitation_settings, owner, contract.id, recipient_phone=recipient.phone_e164,
    )

    def unexpected_lock(*args):
        pytest.fail("Договор заблокирован до проверки роли")

    monkeypatch.setattr(service.repository, "lock_contract", unexpected_lock)
    with pytest.raises(NotFoundError):
        service.revoke(db, other, contract.id, issued.id)
    assert db.get(ContractInvitation, issued.id).status == InvitationStatus.PENDING


def test_revoke_checks_owner_again_after_locking(scenario, invitation_settings, monkeypatch):
    db, owner, recipient, _, contract, _ = scenario
    issued = service.issue_invitation(
        db, invitation_settings, owner, contract.id, recipient_phone=recipient.phone_e164,
    )
    lock_contract = service.repository.lock_contract

    def lock_and_deactivate_owner(session, contract_id):
        locked = lock_contract(session, contract_id)
        owner.deactivated_at = datetime.now(UTC)
        session.flush()
        return locked

    monkeypatch.setattr(service.repository, "lock_contract", lock_and_deactivate_owner)
    with pytest.raises(NotFoundError):
        service.revoke(db, owner, contract.id, issued.id)
    assert db.get(ContractInvitation, issued.id).status == InvitationStatus.PENDING
