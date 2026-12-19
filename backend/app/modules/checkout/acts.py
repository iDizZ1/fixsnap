"""Снимок и атомарное завершение выезда в транзакции второй подписи."""

import json
from uuid import uuid4

from app.modules.acts import repository, service
from app.modules.acts.exceptions import ActRevisionConflictError
from app.modules.acts.models import Act, ActRevision
from app.modules.acts.security import canonical_bytes, snapshot_digest
from app.modules.checkout import view
from app.modules.checkout.state import NotReady, State, load, require
from app.modules.inventory.schemas import MAX_REVISION
from app.modules.maintenance.models import ItemObservation
from app.modules.notifications import events as notifications


def ready(state):
    info = view.summary(state)
    require(state.lifecycle == "CHECKOUT" and state.obj.version < MAX_REVISION)
    if not info["ready_for_signature"]:
        raise NotReady(details={"blocking_reasons": info["blocking_reasons"]})
    view.verify_photos(state)
    return info


def snapshot(state):
    info = ready(state)
    base = state.base
    data = dict(
        schema_version=1, kind="MOVE_OUT", settlement_policy_version=1,
        consent_text="Я проверил акт и согласен, кроме отмеченных разногласий",
        contract=state.terms, property=base.snapshot["property"],
        move_in_revision_id=base.id, move_in_sha256=base.sha256,
        inventory_id=state.ctx.inventory.id, inventory_revision=state.ctx.inventory.revision,
        participants=[dict(user_id=p.user_id, role=p.role, full_name=u.full_name,
                           phone_e164=u.phone_e164, email=u.email)
                      for p, u in state.ctx.participants],
        checkout=view.fields(state.obj),
        pairs=view.pairs(state, state.tasks.values(), snapshot=True),
        settlement=view.settlement(state), has_disagreements=info["has_disagreements"],
    )
    return json.loads(canonical_bytes(data))


def prepare(db, actor, contract, command):
    with service.mutation(db):
        state = load(db, actor, contract, owner=True)
        current = state.rev
        if current and state.frozen:
            require(current.state == "PREPARED"
                    and current.checkout_version == command.expected_version)
            verify(db, state.ctx, current)
            return service.result(db, state.ctx, state.act, current)
        state.check(command.expected_version)
        data = snapshot(state)
        digest = snapshot_digest(data)
        if current:
            if current.sha256 == digest:
                return service.result(db, state.ctx, state.act, current)
            service.supersede(db, current, state.now)
        act = state.act
        if not act:
            act = Act(id=uuid4(), contract_id=contract, kind="MOVE_OUT")
            db.add(act)
            db.flush()
        revision = ActRevision(
            id=uuid4(), act_id=act.id, kind="MOVE_OUT", checkout_id=state.obj.id,
            checkout_version=state.obj.version, revision_number=repository.next_number(db, act.id),
            inventory_revision=state.ctx.inventory.revision, sha256=digest, snapshot=data,
            state="PREPARED",
        )
        db.add(revision)
        notifications.publish(
            db, notifications.EventType.ACT_READY_FOR_SIGNATURE, contract, revision.id,
            actor_id=actor,
        )
        return service.result(db, state.ctx, act, revision)


def verify(db, context, revision):
    state = State(db, context)
    ready(state)
    active = service.active_signatures(db, revision)
    data = revision.snapshot
    if (state.rev != revision or revision.checkout_id != state.obj.id
            or revision.checkout_version != state.obj.version
            or data["move_in_sha256"] != state.base.sha256
            or snapshot_digest(data) != revision.sha256
            or data["settlement"] != view.settlement(state)
            or {(p["user_id"], p["role"]) for p in data["participants"]}
            != {(str(p.user_id), p.role) for p, _ in context.participants}
            or (not active and snapshot_digest(snapshot(state)) != revision.sha256)):
        raise ActRevisionConflictError()
    return active


def finalize(db, context, revision, now):
    db.flush()
    active = verify(db, context, revision)
    require({sig.role for sig in active} == {"OWNER", "TENANT"})
    state = State(db, context)
    state.now = now
    state.obj.status, state.obj.completed_at = "COMPLETED", now
    state.record("COMPLETED", dict(revision_id=str(revision.id)), final=True)
    revision.finalized_checkout_version = state.obj.version
    revision.finalized_inventory_revision = context.inventory.revision
    revision.state, revision.signed_at = "SIGNED", now
    context.contract.lifecycle_status = "ARCHIVED"
    context.contract.archived_at = now
    repository.invalidate_challenges(db, revision.id, now)
    for item_id in {t.item_id for t in state.tasks.values() if t.item_id}:
        db.add(ItemObservation(
            inventory_item_id=item_id, move_out_revision_id=revision.id,
            reported_by_user_id=context.actor_id, kind="MOVE_OUT", observed_at=now,
            note="Позиции сторон сохранены в подписанном акте выезда",
        ))
