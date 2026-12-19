"""Первая подпись, отзыв и атомарное завершение акта заезда."""

from datetime import UTC, datetime
from uuid import UUID, uuid4

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.exceptions import InvalidStateError, PermissionDeniedError
from app.modules.acts import challenges, repository, schemas, service
from app.modules.acts.enums import ActRevisionState
from app.modules.acts.exceptions import ActRevisionConflictError, CurrentContractExistsError
from app.modules.acts.models import ActRevision, ActSignature
from app.modules.auth.config import AuthSettings
from app.modules.contracts.enums import ContractRole, ContractStatus
from app.modules.contracts.models import Contract
from app.modules.documents import sources
from app.modules.inventory import revisions
from app.modules.inventory.enums import InventoryStatus
from app.modules.notifications import events as notifications


def _finalize_move_in(
    db: Session, context: repository.LockedContext, revision: ActRevision, now: datetime,
) -> None:
    """Только после проверки двух разных ролей на одной редакции под общим lock."""
    # Квартира уже заблокирована: два черновика не могут стать действующими одновременно.
    if db.scalar(select(Contract.id).where(
        Contract.property_id == context.property.id, Contract.id != context.contract.id,
        Contract.lifecycle_status.in_([ContractStatus.ACTIVE, ContractStatus.CHECKOUT]),
    ).limit(1)) is not None:
        raise CurrentContractExistsError()
    revision.finalized_inventory_revision = revisions.bump_inventory_revision(context.inventory)
    context.inventory.status = InventoryStatus.LOCKED
    context.inventory.locked_at = now
    context.contract.lifecycle_status = ContractStatus.ACTIVE
    revision.state = ActRevisionState.SIGNED
    revision.signed_at = now
    repository.invalidate_challenges(db, revision.id, now)


def sign_act(
    db: Session, actor_id: UUID, contract_id: UUID, revision_id: UUID,
    command: schemas.SignCommand, settings: AuthSettings, client_ip: str,
) -> schemas.ActMutationResult:
    try:
        with service.mutation(db):
            context = repository.lock_context(db, contract_id, actor_id)
            act, revision = repository.lock_revision(db, contract_id, revision_id)
            active = service.require_signable(db, context, revision, command.expected_sha256)
            if any(sig.user_id == actor_id or sig.role == context.role for sig in active):
                raise InvalidStateError("Участник уже подписал эту редакцию")
            if len(active) > 1:
                raise InvalidStateError("Акт уже подписан")
            challenge = challenges.verify_signature_code(
                db, context, revision, command, settings, client_ip,
            )
            now = datetime.now(UTC)
            if challenge.expires_at <= now:
                # Код мог истечь между проверкой и фиксацией. Не потребляем его.
                raise InvalidStateError("Истёк срок действия кода подписи")
            challenge.consumed_at = now
            db.add(ActSignature(
                id=uuid4(), revision_id=revision.id, user_id=actor_id, role=context.role,
                challenge_id=challenge.id, signed_at=now,
            ))
            if active:
                if {active[0].role, context.role} != {ContractRole.OWNER, ContractRole.TENANT}:
                    raise InvalidStateError("Требуются подписи обеих сторон")
                if act.kind == "MOVE_OUT":
                    from app.modules.checkout.acts import finalize

                    finalize(db, context, revision, now)
                else:
                    _finalize_move_in(db, context, revision, now)
                db.flush()
                sources.enqueue_signed_act(db, revision.id)
                notifications.publish(
                    db, notifications.EventType.ACT_SIGNED, contract_id, revision.id,
                )
            return service.result(db, context, act, revision)
    except IntegrityError as error:
        # Индекс БД остаётся последней защитой при записи из другого сервиса.
        if getattr(getattr(error.orig, "diag", None), "constraint_name", None) == (
            "uq_properties_current_contract"
        ):
            raise CurrentContractExistsError() from None
        raise


def revoke_first_signature(
    db: Session, actor_id: UUID, contract_id: UUID, revision_id: UUID,
    command: schemas.RevisionCommand,
) -> schemas.ActMutationResult:
    with service.mutation(db):
        context = repository.lock_context(db, contract_id, actor_id)
        act, revision = repository.lock_revision(db, contract_id, revision_id)
        if (revision.state != ActRevisionState.PREPARED
                or revision.sha256 != command.expected_sha256):
            raise ActRevisionConflictError()
        active = service.active_signatures(db, revision)
        if len(active) != 1:
            raise InvalidStateError("Отзыв доступен только до второй подписи")
        if active[0].user_id != actor_id:
            raise PermissionDeniedError("Можно отозвать только собственную подпись")
        # Даже если вторая сторона деактивирована, первая может снять свою блокировку.
        now = datetime.now(UTC)
        active[0].revoked_at = max(now, active[0].signed_at)
        service.supersede(db, revision, now)
        return service.result(db, context, act, revision)
