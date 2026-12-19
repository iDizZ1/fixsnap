from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime, timedelta
from hmac import compare_digest
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.exceptions import (
    BusinessValidationError,
    InvalidStateError,
    ServiceUnavailableError,
)
from app.modules.auth.security import normalize_phone
from app.modules.contracts.enums import ContractRole, ContractStatus
from app.modules.contracts.models import Contract, ContractParticipant
from app.modules.contracts.permissions import require_contract_role
from app.modules.invitations import repository
from app.modules.invitations.config import InvitationSettings
from app.modules.invitations.enums import InvitationRateScope as Scope
from app.modules.invitations.enums import InvitationStatus as Status
from app.modules.invitations.exceptions import (
    InvalidInvitationError,
    InvitationAlreadyAcceptedError,
    InvitationAlreadyExistsError,
    InvitationExpiredError,
    TenantAlreadyExistsError,
)
from app.modules.invitations.models import ContractInvitation
from app.modules.invitations.rate_limits import consume_rate_limits
from app.modules.invitations.schemas import (
    InvitationAccepted,
    InvitationCredentials,
    InvitationDetails,
    InvitationIssued,
    InvitationList,
    InvitationPreview,
)
from app.modules.invitations.security import (
    build_invite_url,
    generate_code,
    generate_token,
    hash_token,
    make_code_hmac,
)
from app.modules.notifications import events as notifications
from app.modules.users.models import User

_SECRET_CONSTRAINTS = {
    "uq_contract_invitations_token_hash",
    "uq_contract_invitations_recipient_phone_e164_code_hmac",
}


def _constraint_name(error: IntegrityError) -> str | None:
    return getattr(getattr(error.orig, "diag", None), "constraint_name", None)


@contextmanager
def _write(db: Session) -> Iterator[None]:
    try:
        yield
        db.commit()
    except Exception:
        db.rollback()
        raise


def _effective_status(invitation: ContractInvitation, now: datetime) -> Status:
    if invitation.status == Status.PENDING and now >= invitation.expires_at:
        return Status.EXPIRED
    return invitation.status


def _summary(invitation: ContractInvitation, now: datetime) -> dict:
    return {
        "id": invitation.id,
        "contract_id": invitation.contract_id,
        "status": _effective_status(invitation, now),
        "recipient_phone_e164": invitation.recipient_phone_e164,
        "created_at": invitation.created_at,
        "expires_at": invitation.expires_at,
    }


def _details(invitation: ContractInvitation, now: datetime) -> InvitationDetails:
    return InvitationDetails(
        **_summary(invitation, now),
        accepted_by_user_id=invitation.accepted_by_user_id,
        accepted_at=invitation.accepted_at,
        revoked_at=invitation.revoked_at,
    )


def _require_open_contract(db: Session, contract: Contract, recipient_id: UUID | None) -> None:
    if contract.lifecycle_status != ContractStatus.DRAFT:
        raise InvalidStateError()
    participants = repository.get_participants(db, contract.id)
    if any(item.role == ContractRole.TENANT for item in participants):
        raise TenantAlreadyExistsError()
    if any(item.user_id == recipient_id for item in participants):
        raise InvalidStateError()


def _issue(
    db: Session, settings: InvitationSettings, contract_id: UUID, actor_id: UUID,
    phone: str, now: datetime,
) -> InvitationIssued:
    # Сохраняем закрытие предыдущей записи до SAVEPOINT для генерации секретов.
    db.flush()
    for _ in range(8):
        token, code = generate_token(), generate_code()
        invitation = ContractInvitation(
            contract_id=contract_id,
            created_by_user_id=actor_id,
            recipient_phone_e164=phone,
            token_hash=hash_token(token),
            code_hmac=make_code_hmac(settings, phone, code),
            status=Status.PENDING,
            created_at=now,
            updated_at=now,
            expires_at=now + timedelta(seconds=settings.ttl_seconds),
        )
        try:
            with db.begin_nested():
                db.add(invitation)
                db.flush()
        except IntegrityError as error:
            if _constraint_name(error) not in _SECRET_CONSTRAINTS:
                raise
            continue
        return InvitationIssued(
            **_summary(invitation, now), token=token, code=code,
            invite_url=build_invite_url(settings, token),
        )
    raise ServiceUnavailableError()


def issue_invitation(
    db: Session, settings: InvitationSettings, actor: User, contract_id: UUID, *,
    recipient_phone: str | None = None, previous_id: UUID | None = None,
) -> InvitationIssued:
    actor_id = actor.id
    normalized_phone = None
    if recipient_phone is not None:
        try:
            normalized_phone = normalize_phone(recipient_phone)
        except ValueError as error:
            raise BusinessValidationError(str(error)) from None
        if normalized_phone == actor.phone_e164:
            raise BusinessValidationError("Укажите телефон арендатора")
    # Чужие запросы не должны расходовать лимит выдачи по договору.
    require_contract_role(db, contract_id, actor_id, ContractRole.OWNER)
    consume_rate_limits(
        db, settings,
        (
            (Scope.ISSUE_USER, str(actor_id), settings.issue_user_limit),
            (Scope.ISSUE_CONTRACT, str(contract_id), settings.issue_contract_limit),
        ),
        settings.issue_window_seconds, datetime.now(UTC),
    )
    try:
        with _write(db):
            contract = repository.lock_contract(db, contract_id)
            require_contract_role(db, contract.id, actor_id, ContractRole.OWNER)
            _require_open_contract(db, contract, None)
            old = (
                repository.get_invitation(db, contract.id, previous_id, lock=True)
                if previous_id is not None else repository.get_pending(db, contract.id)
            )
            now = datetime.now(UTC)
            if old is not None:
                status = _effective_status(old, now)
                if previous_id is None and status == Status.PENDING:
                    raise InvitationAlreadyExistsError()
                if status not in {Status.PENDING, Status.EXPIRED}:
                    raise InvalidStateError()
                old.status = Status.EXPIRED if status == Status.EXPIRED else Status.REVOKED
                if old.status == Status.REVOKED:
                    old.revoked_at = now
            if previous_id is not None and old is not None:
                normalized_phone = old.recipient_phone_e164
                if old.status == Status.EXPIRED:
                    pending = repository.get_pending(db, contract.id)
                    if pending is not None:
                        if _effective_status(pending, now) == Status.PENDING:
                            raise InvitationAlreadyExistsError()
                        pending.status = Status.EXPIRED
            if normalized_phone is None:
                raise BusinessValidationError()
            if normalized_phone == actor.phone_e164:
                raise BusinessValidationError("Укажите телефон арендатора")
            return _issue(db, settings, contract.id, actor_id, normalized_phone, now)
    except IntegrityError as error:
        if _constraint_name(error) == "uq_contract_invitations_pending_contract":
            raise InvitationAlreadyExistsError() from None
        raise


def list_invitations(
    db: Session, actor: User, contract_id: UUID, limit: int, offset: int,
) -> InvitationList:
    require_contract_role(db, contract_id, actor.id, ContractRole.OWNER)
    items, total = repository.list_invitations(db, contract_id, limit, offset)
    now = datetime.now(UTC)
    return InvitationList(
        items=[_details(invitation, now) for invitation in items],
        limit=limit, offset=offset, total=total,
    )


def get_details(
    db: Session, actor: User, contract_id: UUID, invitation_id: UUID,
) -> InvitationDetails:
    require_contract_role(db, contract_id, actor.id, ContractRole.OWNER)
    return _details(repository.get_invitation(db, contract_id, invitation_id), datetime.now(UTC))


def revoke(
    db: Session, actor: User, contract_id: UUID, invitation_id: UUID,
) -> InvitationDetails:
    actor_id = actor.id
    require_contract_role(db, contract_id, actor_id, ContractRole.OWNER)
    with _write(db):
        repository.lock_contract(db, contract_id)
        require_contract_role(db, contract_id, actor_id, ContractRole.OWNER)
        invitation = repository.get_invitation(db, contract_id, invitation_id, lock=True)
        now = datetime.now(UTC)
        status = _effective_status(invitation, now)
        if status == Status.EXPIRED:
            raise InvitationExpiredError()
        if status != Status.PENDING:
            raise InvalidStateError()
        invitation.status = Status.REVOKED
        invitation.revoked_at = now
        return _details(invitation, now)


def expire_invitations(db: Session, now: datetime, *, limit: int | None = None) -> int:
    """Фиксирует истечение в том же порядке блокировок, что и выдача."""
    with _write(db):
        query = (
            select(Contract.id).join(ContractInvitation)
            .where(ContractInvitation.status == Status.PENDING,
                   ContractInvitation.expires_at <= now)
            .order_by(Contract.id).limit(limit)
            .with_for_update(of=Contract, skip_locked=True)
        )
        contract_ids = list(db.scalars(query))
        count = 0
        for contract_id in contract_ids:
            invitation = repository.get_pending(db, contract_id)
            if invitation is not None and _effective_status(invitation, now) == Status.EXPIRED:
                invitation.status = Status.EXPIRED
                count += 1
        return count


def _find_candidate(
    db: Session, settings: InvitationSettings, actor: User,
    credentials: InvitationCredentials, client_ip: str,
) -> ContractInvitation:
    consume_rate_limits(
        db, settings,
        (
            (Scope.REDEEM_USER, str(actor.id), settings.redeem_user_limit),
            (Scope.REDEEM_PHONE, actor.phone_e164, settings.redeem_phone_limit),
            (Scope.REDEEM_IP, client_ip, settings.redeem_ip_limit),
        ),
        settings.redeem_window_seconds, datetime.now(UTC),
    )
    statement = select(ContractInvitation).where(
        ContractInvitation.recipient_phone_e164 == actor.phone_e164,
    )
    if credentials.token is not None:
        statement = statement.where(ContractInvitation.token_hash == hash_token(credentials.token))
    else:
        assert credentials.code is not None
        digest = make_code_hmac(settings, actor.phone_e164, credentials.code)
        statement = statement.where(ContractInvitation.code_hmac == digest)
    invitation = db.scalar(statement)
    if invitation is None:
        raise InvalidInvitationError()
    return invitation


def _validate_candidate(
    settings: InvitationSettings, invitation: ContractInvitation, actor: User,
    credentials: InvitationCredentials, now: datetime, *, accepting: bool,
) -> None:
    if (
        actor.deactivated_at is not None
        or actor.phone_verified_at is None
        or actor.phone_e164 != invitation.recipient_phone_e164
    ):
        raise InvalidInvitationError()
    if credentials.token is not None:
        valid = compare_digest(invitation.token_hash, hash_token(credentials.token))
    else:
        assert credentials.code is not None
        digest = make_code_hmac(settings, actor.phone_e164, credentials.code)
        valid = compare_digest(invitation.code_hmac, digest)
    if not valid:
        raise InvalidInvitationError()
    status = _effective_status(invitation, now)
    if status == Status.EXPIRED:
        raise InvitationExpiredError()
    if status == Status.ACCEPTED and accepting and invitation.accepted_by_user_id == actor.id:
        raise InvitationAlreadyAcceptedError()
    if status != Status.PENDING:
        raise InvalidInvitationError()


def preview(
    db: Session, settings: InvitationSettings, actor: User,
    credentials: InvitationCredentials, client_ip: str,
) -> InvitationPreview:
    invitation = _find_candidate(db, settings, actor, credentials, client_ip)
    _validate_candidate(
        settings, invitation, actor, credentials, datetime.now(UTC), accepting=False,
    )
    contract = invitation.contract
    _require_open_contract(db, contract, actor.id)
    return InvitationPreview(
        invitation_id=invitation.id, city=contract.property.city, expires_at=invitation.expires_at,
    )


def accept(
    db: Session, settings: InvitationSettings, actor: User,
    credentials: InvitationCredentials, client_ip: str,
) -> InvitationAccepted:
    candidate = _find_candidate(db, settings, actor, credentials, client_ip)
    try:
        with _write(db):
            contract = repository.lock_contract(db, candidate.contract_id)
            invitation = repository.get_invitation(db, contract.id, candidate.id, lock=True)
            actor = db.get(User, actor.id, with_for_update=True, populate_existing=True)
            if actor is None:
                raise InvalidInvitationError()
            now = datetime.now(UTC)
            _validate_candidate(settings, invitation, actor, credentials, now, accepting=True)
            _require_open_contract(db, contract, actor.id)
            db.add(ContractParticipant(
                contract_id=contract.id, user_id=actor.id, role=ContractRole.TENANT, joined_at=now,
            ))
            invitation.status = Status.ACCEPTED
            invitation.accepted_by_user_id = actor.id
            invitation.accepted_at = now
            notifications.publish(
                db, notifications.EventType.INVITATION_ACCEPTED, contract.id, invitation.id,
                role=ContractRole.OWNER, actor_id=actor.id,
            )
            return InvitationAccepted(
                invitation_id=invitation.id,
                contract_id=contract.id,
                property_id=contract.property_id,
            )
    except IntegrityError as error:
        constraint = _constraint_name(error)
        if constraint == "uq_contract_participants_contract_id_role":
            raise TenantAlreadyExistsError() from None
        if constraint == "uq_contract_participants_contract_id_user_id":
            raise InvalidStateError() from None
        raise
