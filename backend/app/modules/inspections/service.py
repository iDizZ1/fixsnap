"""Изменения осмотра выполняются под блокировкой договора."""

from contextlib import contextmanager

from sqlalchemy import func, select

from app.core.exceptions import InvalidStateError, NotFoundError
from app.modules.contracts.enums import ContractRole
from app.modules.inspections import baseline, comparison, reports
from app.modules.inspections import repository as repo
from app.modules.inspections.exceptions import AlreadyOpen, NotReady
from app.modules.inspections.models import Inspection, InspectionEvent
from app.modules.inventory.revisions import lock_inventory_for_action
from app.modules.media.enums import WriteOutcome
from app.modules.media.repository import get_journal_for_photo
from app.modules.media.service import queue_cleanup
from app.modules.notifications import events as notifications


@contextmanager
def transaction(db):
    try:
        yield
        db.commit()
    except Exception:
        db.rollback()
        raise


def event(db, obj, actor, name, now, **payload):
    row = InspectionEvent(
        inspection_id=obj.id, actor_id=actor, event_type=name, occurred_at=now,
        inspection_version=obj.version, payload=payload,
    )
    db.add(row)
    db.flush()
    return row


def create(db, actor, contract, body):
    with transaction(db):
        inventory = lock_inventory_for_action(db, contract, actor, repo.OWNER)
        if db.scalar(select(Inspection.id).where(
            Inspection.contract_id == contract,
            Inspection.status.in_(("REQUESTED", "IN_PROGRESS", "SUBMITTED")),
        )):
            raise AlreadyOpen()
        now = db.scalar(select(func.clock_timestamp()))
        obj = baseline.build(db, inventory, actor, body, now)
        event(db, obj, actor, "REQUESTED", now, room_ids=list(map(str, body.room_ids)))
        notifications.publish(
            db, notifications.EventType.INSPECTION_REQUESTED, contract, obj.id,
            role=ContractRole.TENANT, actor_id=actor,
        )
        return repo.View(db, obj, actor).card()


def discard(db, photo):
    if photo.sealed_at:
        raise InvalidStateError()
    journal = get_journal_for_photo(db, photo)
    db.delete(photo)
    queue_cleanup(db, journal, WriteOutcome.CONFIRMED)


def ready(db, view):
    if not view.tasks or len(view.tasks) != len(view.current):
        raise NotReady()
    for task_id, photo in view.current.items():
        entry = get_journal_for_photo(db, photo)
        baseline.require(entry.inspection_task_id == task_id
                         and entry.inspection_id == view.obj.id
                         and entry.expected_sha256 == photo.sha256
                         and entry.contract_id == view.obj.contract_id)


def mutate(db, actor, contract, iid, action, body, task_id=None, media_id=None):
    permission = repo.TENANT if action in ("START", "SUBMIT", "DELETE") else repo.OWNER
    with transaction(db):
        if action == "DELETE":
            from app.modules.inspections.models import InspectionPhoto

            obj = repo.get(db, actor, contract, iid)
            photo = db.get(InspectionPhoto, media_id)
            if (not photo or photo.inspection_id != iid or photo.task_id != task_id
                    or (not photo.sealed_at and actor != obj.assigned_to_user_id)):
                raise NotFoundError()
            # Не повышаем общий захват до эксклюзивного, повторяем проверку под lock.
            db.rollback()
        obj = repo.get(db, actor, contract, iid, permission)
        view = repo.View(db, obj, actor)
        task = view.task(task_id) if task_id else None
        now = view.now
        if action == "DELETE" and not any(p.id == media_id for p in view.photos):
            raise NotFoundError()
        repo.version(obj, body.expected_version)
        if action not in view.actions(task):
            if ((action == "SUBMIT" and obj.status == "IN_PROGRESS")
                    or (action == "COMPLETE" and obj.status == "SUBMITTED")):
                raise NotReady()
            if action == "RETAKE" and obj.status == "SUBMITTED":
                from app.modules.inspections.exceptions import Quota

                raise Quota()
            raise InvalidStateError()
        obj.version += 1
        if action == "START":
            obj.status, obj.started_at = "IN_PROGRESS", now
            event(db, obj, actor, "STARTED", now)
        elif action == "DELETE":
            photo = view.current[task_id]
            if photo.id != media_id:
                raise InvalidStateError()
            discard(db, photo)
            return dict(inspection_id=iid, task_id=task_id, id=media_id,
                        inspection_version=obj.version)
        elif action == "SUBMIT":
            ready(db, view)
            obj.status, obj.submitted_at = "SUBMITTED", now
            obj.submission_number += 1
            for p in view.current.values():
                p.sealed_at = p.sealed_at or now
            event(db, obj, actor, "SUBMITTED", now, submission_number=obj.submission_number,
                  photo_ids=[str(view.current[k].id) for k in view.tasks])
        elif action == "ASSESS":
            comparison.assess(db, view, task, body)
        elif action == "RETAKE":
            event(db, obj, actor, "RETAKE_REQUESTED", now, **comparison.retake(view, body))
        elif action == "COMPLETE":
            ready(db, view)
            # Статус и снимок отчёта с хешем сохраняются одним UPDATE.
            with db.no_autoflush:
                reports.finalize(view, body)
            final = event(db, obj, actor, "COMPLETED", now, report_sha256=obj.report_sha256)
            reports.observe(db, view, final, body)
        elif action == "CANCEL":
            for p in view.current.values():
                if not p.sealed_at:
                    discard(db, p)
            obj.status, obj.cancelled_at = "CANCELLED", now
            obj.cancelled_by_user_id, obj.cancel_reason = actor, body.reason
            event(db, obj, actor, "CANCELLED", now, reason=body.reason)
        db.flush()
        return repo.View(db, obj, actor).card()
