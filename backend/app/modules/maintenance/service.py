"""Одна версия, одно событие и одна транзакция на команду."""

from contextlib import contextmanager
from datetime import datetime
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.exceptions import InvalidStateError, NotFoundError, PermissionDeniedError
from app.modules.contracts.enums import ContractRole
from app.modules.contracts.permissions import ContractPermission as Permission
from app.modules.maintenance import repository as repo
from app.modules.maintenance import schemas as dto
from app.modules.maintenance.config import get_maintenance_settings
from app.modules.maintenance.enums import (
    Action,
    EventType,
    MaintenanceStatus,
    ObservationKind,
    OwnerResponse,
    Phase,
    RepairOption,
    ResultKind,
)
from app.modules.maintenance.exceptions import PhotosRequired, RequestQuotaExceeded
from app.modules.maintenance.models import ItemObservation, MaintenanceEvent
from app.modules.maintenance.models import MaintenanceRequest as Ticket
from app.modules.maintenance.rules import choices
from app.modules.media.enums import WriteOutcome
from app.modules.media.repository import get_journal_for_photo
from app.modules.media.service import queue_cleanup
from app.modules.notifications import events as notifications


@contextmanager
def transaction(db: Session):
    try:
        yield
        db.commit()
    except Exception:
        db.rollback()
        raise


def available(ctx, ticket, before, after):
    return choices(
        ctx.role, ctx.lifecycle, ticket.status, ticket.created_by_user_id == ctx.actor_id,
        ticket.is_urgent, ticket.repair_option, ticket.version, before, after,
        get_maintenance_settings(),
    )


def summary(ctx, ticket, item, before, after):
    allowed = available(ctx, ticket, before, after)
    return dto.Summary.model_validate({
        **{c.name: getattr(ticket, c.name) for c in Ticket.__table__.columns},
        **item.model_dump(),
        "before_photo_count": before, "after_photo_count": after,
        "allowed_actions": allowed.actions, "repair_options": allowed.options,
        "owner_responses": allowed.responses,
    })


def details(db, ctx, ticket, item):
    photos = repo.photos(db, ticket.id)
    before = sum(p.phase == Phase.BEFORE for p in photos)
    data = summary(ctx, ticket, item, before, len(photos) - before)
    return dto.Details(**data.model_dump(), photos=photos)


def read(db: Session, actor: UUID, contract: UUID, request_id: UUID) -> dto.Details:
    ctx = repo.access(db, actor, contract)
    ticket = repo.get_ticket(db, actor, contract, request_id)
    item = repo.item_context(db, ctx, ticket.inventory_item_id, ticket.move_in_revision_id)
    return details(db, ctx, ticket, item)


def record(db: Session, ticket: Ticket, actor: UUID, event_type: EventType,
           previous: MaintenanceStatus | None, now: datetime, payload: dict,
           comment: str | None = None) -> MaintenanceEvent:
    if previous is not None:
        ticket.version += 1
    ticket.updated_at = now
    db.flush()
    event = MaintenanceEvent(
        request_id=ticket.id, actor_id=actor, request_version=ticket.version,
        event_type=event_type, from_status=previous, to_status=ticket.status,
        created_at=now, payload=payload, comment=comment,
    )
    db.add(event)
    db.flush()
    if event_type == EventType.SUBMITTED:
        db.add(ItemObservation(
            inventory_item_id=ticket.inventory_item_id, maintenance_request_id=ticket.id,
            event_id=event.id, reported_by_user_id=actor, kind=ObservationKind.ISSUE_REPORTED,
            condition=ticket.reported_condition, note=ticket.description, observed_at=now,
        ))
    elif event_type == EventType.RESOLUTION_RECORDED:
        db.add(ItemObservation(
            inventory_item_id=ticket.inventory_item_id, maintenance_request_id=ticket.id,
            event_id=event.id, reported_by_user_id=actor, kind=ObservationKind.REPAIR_RESULT,
            condition=ticket.result_condition, note=ticket.resolution_text, observed_at=now,
        ))
    return event


def create(db: Session, actor: UUID, contract: UUID, body: dto.CreateDraft) -> dto.Details:
    with transaction(db):
        ctx = repo.access(db, actor, contract, Permission.MANAGE_MAINTENANCE_DRAFT, lock=True)
        item = repo.item_context(db, ctx, body.inventory_item_id)
        settings = get_maintenance_settings()
        total, drafts = repo.request_counts(db, ctx.inventory_id)
        if total >= settings.max_requests or drafts >= settings.max_drafts:
            raise RequestQuotaExceeded()
        now = db.scalar(select(func.clock_timestamp()))
        ticket = Ticket(
            **body.model_dump(), created_by_user_id=actor, status=MaintenanceStatus.DRAFT,
            version=1, move_in_revision_id=item.move_in_revision_id, created_at=now,
        )
        db.add(ticket)
        record(db, ticket, actor, EventType.CREATED, None, now, body.model_dump(mode="json"))
        return details(db, ctx, ticket, item)


_PERMISSIONS = {
    Action.EDIT_DRAFT: Permission.MANAGE_MAINTENANCE_DRAFT,
    Action.SUBMIT: Permission.MANAGE_MAINTENANCE_DRAFT,
    Action.CHOOSE_OPTION: Permission.MANAGE_MAINTENANCE_DRAFT,
    Action.REMOVE_BEFORE: Permission.MANAGE_MAINTENANCE_DRAFT,
    Action.CANCEL: Permission.CANCEL_MAINTENANCE_DRAFT,
    Action.RESPOND: Permission.RESPOND_MAINTENANCE,
    Action.COMMENT: Permission.UPDATE_MAINTENANCE,
    Action.RESOLVE: Permission.UPDATE_MAINTENANCE,
    Action.CLOSE: Permission.UPDATE_MAINTENANCE,
}


def _choose(ticket, option, actor, now):
    ticket.repair_option = option
    if option == RepairOption.RECORD_ONLY:
        ticket.status = MaintenanceStatus.CLOSED
        ticket.result_kind = ResultKind.RECORDED_ONLY
        ticket.closed_at = now
        ticket.closed_by_user_id = actor
    elif option == RepairOption.SELF_REPAIR:
        ticket.status = MaintenanceStatus.IN_PROGRESS
    else:
        ticket.status = MaintenanceStatus.OPEN


def _remove(db, photos):
    for photo in photos:
        entry = get_journal_for_photo(db, photo)
        db.delete(photo)
        queue_cleanup(db, entry, WriteOutcome.CONFIRMED)


def mutate(db: Session, actor: UUID, contract: UUID, request_id: UUID,
           action: Action, body: dto.Command, media_id: UUID | None = None) -> dto.Details:
    with transaction(db):
        ctx, ticket, item = repo.lock_request(db, actor, contract, request_id, _PERMISSIONS[action])
        previous = ticket.status
        if (_PERMISSIONS[action] == Permission.MANAGE_MAINTENANCE_DRAFT
                and ticket.created_by_user_id != actor):
            raise PermissionDeniedError()
        photos = repo.photos(db, request_id)
        before = [p for p in photos if p.phase == Phase.BEFORE]
        selected = [p for p in before if p.id == media_id]
        if action == Action.REMOVE_BEFORE and not selected:
            raise NotFoundError()
        allowed = available(ctx, ticket, len(before), len(photos) - len(before))
        if action == Action.SUBMIT and previous == MaintenanceStatus.DRAFT and not before:
            raise PhotosRequired()
        if (action == Action.RESOLVE and previous == MaintenanceStatus.IN_PROGRESS
                and len(photos) == len(before)):
            raise PhotosRequired()
        if action not in allowed.actions:
            raise InvalidStateError()
        repo.check_version(ticket, body.expected_version)
        now = db.scalar(select(func.clock_timestamp()))
        payload = {}
        comment = None
        match action:
            case Action.EDIT_DRAFT:
                changes = body.model_dump(exclude_unset=True, exclude={"expected_version"})
                payload = {"previous": {key: getattr(ticket, key) for key in changes},
                           "changes": changes}
                for key, value in changes.items():
                    setattr(ticket, key, value)
                event = EventType.DRAFT_UPDATED
            case Action.CANCEL:
                _remove(db, photos)
                ticket.cancelled_at = now
                ticket.status = MaintenanceStatus.CANCELLED
                payload = {"photo_ids": [str(p.id) for p in photos]}
                event = EventType.DRAFT_CANCELLED
            case Action.REMOVE_BEFORE:
                _remove(db, selected)
                payload = {"photo_id": str(media_id), "phase": Phase.BEFORE}
                event = EventType.PHOTO_REMOVED
            case Action.SUBMIT | Action.CHOOSE_OPTION:
                if body.repair_option not in allowed.options:
                    raise InvalidStateError()
                payload = {"repair_option": body.repair_option, "previous": ticket.repair_option}
                if action == Action.SUBMIT:
                    ticket.submitted_at = now
                    payload.update(
                        description=ticket.description,
                        reported_condition=ticket.reported_condition,
                        is_urgent=ticket.is_urgent, before_photo_ids=[str(p.id) for p in before],
                    )
                    event = EventType.SUBMITTED
                else:
                    event = EventType.OPTION_CHANGED
                _choose(ticket, body.repair_option, actor, now)
                payload["result_kind"] = ticket.result_kind
            case Action.RESPOND:
                if body.owner_response not in allowed.responses:
                    raise InvalidStateError()
                payload = {"owner_response": body.owner_response, "previous": ticket.owner_response}
                ticket.owner_response = body.owner_response
                if body.owner_response != OwnerResponse.NOT_MY_CASE:
                    ticket.status = MaintenanceStatus.IN_PROGRESS
                event, comment = EventType.OWNER_RESPONDED, body.comment
            case Action.COMMENT:
                event, comment = EventType.COMMENT_ADDED, body.comment
            case Action.RESOLVE:
                ticket.status = MaintenanceStatus.RESOLVED
                ticket.result_kind = body.result_kind
                ticket.result_condition = body.result_condition
                ticket.resolution_text = body.resolution_text
                ticket.resolved_at = now
                ticket.resolved_by_user_id = actor
                payload = body.model_dump(mode="json", exclude={"expected_version"})
                payload["after_photo_ids"] = [str(p.id) for p in photos if p.phase == Phase.AFTER]
                event = EventType.RESOLUTION_RECORDED
            case Action.CLOSE:
                ticket.status = MaintenanceStatus.CLOSED
                ticket.closed_at = now
                ticket.closed_by_user_id = actor
                event, comment = EventType.CLOSED, body.comment
            case _:
                raise InvalidStateError()
        entry = record(db, ticket, actor, event, previous, now, payload, comment)
        if event == EventType.SUBMITTED:
            notifications.publish(
                db, notifications.EventType.MAINTENANCE_PUBLISHED, contract, ticket.id,
                role=ContractRole.OWNER, actor_id=actor, key=str(entry.id),
            )
        elif ctx.role == ContractRole.OWNER and event in (
            EventType.OWNER_RESPONDED, EventType.COMMENT_ADDED,
        ):
            notifications.publish(
                db, notifications.EventType.MAINTENANCE_ANSWERED, contract, ticket.id,
                role=ContractRole.TENANT, actor_id=actor, key=str(entry.id),
            )
        return details(db, ctx, ticket, item)
