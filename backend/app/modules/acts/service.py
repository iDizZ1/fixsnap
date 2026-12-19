"""Прикладные операции актов. Снимки не меняются после создания."""

from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime
from uuid import UUID, uuid4

from sqlalchemy.orm import Session

from app.core.exceptions import InvalidStateError
from app.modules.acts import repository, schemas, snapshots
from app.modules.acts.enums import ActDisplayStatus, ActKind, ActRevisionState
from app.modules.acts.exceptions import ActFrozenError, ActRevisionConflictError
from app.modules.acts.models import Act, ActRevision, ActSignature
from app.modules.acts.security import snapshot_digest
from app.modules.inventory import revisions
from app.modules.notifications import events as notifications


@contextmanager
def mutation(db: Session) -> Iterator[None]:
    try:
        yield
        db.commit()
    except Exception:
        db.rollback()
        raise


def _summary(
    act: Act, revision: ActRevision, signatures: list[ActSignature],
) -> schemas.ActRevisionSummary:
    disagreements = revision.snapshot["has_disagreements"] if act.kind == "MOVE_OUT" else any(
        item["review_status"] == "DISAGREEMENT"
        for item in revision.snapshot["review"]["items"]
    )
    if revision.state == ActRevisionState.SUPERSEDED:
        display = ActDisplayStatus.SUPERSEDED
    elif revision.state == ActRevisionState.SIGNED:
        display = (ActDisplayStatus.SIGNED_WITH_DISAGREEMENTS if disagreements
                   else ActDisplayStatus.SIGNED)
    elif any(signature.revoked_at is None for signature in signatures):
        display = ActDisplayStatus.AWAITING_SECOND_SIGNATURE
    else:
        display = ActDisplayStatus.AWAITING_SIGNATURES
    return schemas.ActRevisionSummary(
        id=revision.id, act_id=act.id, kind=act.kind, revision_number=revision.revision_number,
        checkout_id=revision.checkout_id, checkout_version=revision.checkout_version,
        finalized_checkout_version=revision.finalized_checkout_version,
        review_id=revision.review_id, inventory_revision=revision.inventory_revision,
        sha256=revision.sha256, state=revision.state, display_status=display,
        has_disagreements=disagreements, created_at=revision.created_at,
        signed_at=revision.signed_at, superseded_at=revision.superseded_at,
        finalized_inventory_revision=revision.finalized_inventory_revision,
        signatures=[schemas.SignatureDetails.model_validate(signature) for signature in signatures],
    )


def _details(
    act: Act, revision: ActRevision, signatures: list[ActSignature],
) -> schemas.ActRevisionDetails:
    return schemas.ActRevisionDetails(
        **_summary(act, revision, signatures).model_dump(), snapshot=revision.snapshot,
    )


def result(
    db: Session, context: repository.LockedContext, act: Act, revision: ActRevision,
) -> schemas.ActMutationResult:
    db.flush()
    checkout = None
    if revision.checkout_id:
        from app.modules.checkout.models import Checkout

        checkout = db.get(Checkout, revision.checkout_id)
    return schemas.ActMutationResult(
        checkout_version=checkout.version if checkout else None,
        checkout_status=checkout.status if checkout else None,
        act=_details(act, revision, repository.signatures(db, revision.id)),
        inventory_revision=context.inventory.revision, inventory_status=context.inventory.status,
        lifecycle_status=context.contract.lifecycle_status,
    )


def active_signatures(db: Session, revision: ActRevision) -> list[ActSignature]:
    return [signature for signature in repository.signatures(db, revision.id)
            if signature.revoked_at is None]


def supersede(db: Session, revision: ActRevision, now: datetime) -> None:
    revision.state = ActRevisionState.SUPERSEDED
    revision.superseded_at = now
    repository.invalidate_challenges(db, revision.id, now)
    db.flush()


def prepare_move_in(
    db: Session, actor_id: UUID, contract_id: UUID, command: schemas.PrepareCommand,
) -> schemas.ActMutationResult:
    with mutation(db):
        context = repository.lock_context(db, contract_id, actor_id, owner_only=True)
        revisions.check_inventory_revision(context.inventory, command.expected_revision)
        snapshots.require_ready(db, context, command.review_id)
        act = repository.move_in_act(db, contract_id)
        if act is None:
            act = Act(id=uuid4(), contract_id=contract_id, kind=ActKind.MOVE_IN)
            db.add(act)
            db.flush()
        current = repository.current_revision(db, act.id)
        if current is not None:
            if current.state == ActRevisionState.SIGNED:
                raise InvalidStateError("Акт уже подписан")
            if active_signatures(db, current):
                if (current.inventory_revision != context.inventory.revision
                        or current.review_id != command.review_id):
                    raise ActFrozenError()
                return result(db, context, act, current)
        snapshot = snapshots.build_move_in_snapshot(db, context, command.review_id)
        digest = snapshot_digest(snapshot)
        if current is not None:
            if current.sha256 == digest:
                return result(db, context, act, current)
            supersede(db, current, datetime.now(UTC))
        revision = ActRevision(
            id=uuid4(), act_id=act.id, review_id=command.review_id,
            revision_number=repository.next_number(db, act.id),
            inventory_revision=context.inventory.revision, sha256=digest, snapshot=snapshot,
            state=ActRevisionState.PREPARED,
        )
        db.add(revision)
        notifications.publish(
            db, notifications.EventType.ACT_READY_FOR_SIGNATURE, contract_id, revision.id,
            actor_id=actor_id,
        )
        return result(db, context, act, revision)


def get_act(
    db: Session, actor_id: UUID, contract_id: UUID, revision_id: UUID,
) -> schemas.ActRevisionDetails:
    return _details(*repository.read_revision(db, actor_id, contract_id, revision_id))


def list_acts(
    db: Session, actor_id: UUID, contract_id: UUID, limit: int, offset: int,
) -> schemas.ActList:
    rows, total = repository.list_revisions(db, actor_id, contract_id, limit, offset)
    return schemas.ActList(
        items=[_summary(*row) for row in rows], total=total, limit=limit, offset=offset,
    )


def require_signable(
    db: Session, context: repository.LockedContext, revision: ActRevision, expected_sha256: str,
) -> list[ActSignature]:
    if (
        revision.state != ActRevisionState.PREPARED or revision.sha256 != expected_sha256
        or revision.inventory_revision != context.inventory.revision
        or snapshot_digest(revision.snapshot) != revision.sha256
    ):
        raise ActRevisionConflictError()
    if revision.kind == "MOVE_OUT":
        from app.modules.checkout.acts import verify

        return verify(db, context, revision)
    snapshots.require_ready(db, context, revision.review_id)
    active = active_signatures(db, revision)
    if not active:
        # До первой подписи изменения профиля или квартиры требуют новой редакции.
        fresh = snapshots.build_move_in_snapshot(db, context, revision.review_id)
        if snapshot_digest(fresh) != revision.sha256:
            raise ActRevisionConflictError()
    else:
        # После первой подписи подписывается сохранённый снимок, а не новые имена/адрес.
        expected = {(part["user_id"], part["role"]) for part in revision.snapshot["participants"]}
        actual = {(str(part.user_id), part.role.value) for part, _ in context.participants}
        if actual != expected:
            raise ActRevisionConflictError()
    return active
