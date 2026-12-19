"""Входящие уведомления активного участника договора."""

from datetime import datetime
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Response
from pydantic import BaseModel
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.core.exceptions import NotFoundError
from app.db.session import get_db
from app.modules.auth.dependencies import get_current_user
from app.modules.contracts.models import ContractParticipant
from app.modules.notifications.events import EventType
from app.modules.notifications.models import NotificationEvent as Event
from app.modules.notifications.models import UserNotification as Card
from app.modules.users.models import User

router = APIRouter(prefix="/notifications", tags=["Notifications"])
Db = Annotated[Session, Depends(get_db)]
Actor = Annotated[User, Depends(get_current_user)]
Limit = Annotated[int, Query(ge=1, le=100)]
Offset = Annotated[int, Query(ge=0, le=2_147_483_647)]

TEMPLATES = {
    EventType.INVITATION_ACCEPTED: ("Приглашение принято", "К договору присоединился арендатор."),
    EventType.INVENTORY_SUBMITTED: ("Опись на проверке", "Проверьте опись квартиры."),
    EventType.REVIEW_RESPONSE_REQUIRED: (
        "Новая позиция по описи", "Проверьте замечание арендатора.",
    ),
    EventType.ACT_READY_FOR_SIGNATURE: ("Акт готов к подписи", "Откройте редакцию для подписи."),
    EventType.ACT_SIGNED: ("Акт подписан", "Обе стороны подписали акт."),
    EventType.MAINTENANCE_PUBLISHED: ("Новое обращение", "Арендатор опубликовал обращение."),
    EventType.MAINTENANCE_ANSWERED: ("Ответ по обращению", "Владелец ответил по обращению."),
    EventType.INSPECTION_REQUESTED: ("Запрошен осмотр", "Владелец запросил промежуточный осмотр."),
    EventType.CHECKOUT_REMINDER: ("Приближается выезд", "Проверьте плановую дату выезда."),
    EventType.PDF_READY: ("PDF готов", "Документ доступен в карточке договора."),
}

PATHS = {
    "CONTRACT": "",
    "REVIEW": "/inventory/reviews/{object_id}",
    "ACT_REVISION": "/acts/{object_id}",
    "MAINTENANCE_REQUEST": "/maintenance/requests/{object_id}",
    "INSPECTION": "/inspections/{object_id}",
    "CHECKOUT": "/checkout",
    "DOCUMENT": "/documents/{object_id}",
}


class Target(BaseModel):
    type: str
    contract_id: UUID
    object_id: UUID
    path: str


class Notification(BaseModel):
    id: UUID
    event_type: EventType
    title: str
    message: str
    created_at: datetime
    read_at: datetime | None
    target: Target


class Page(BaseModel):
    items: list[Notification]
    total: int
    limit: int
    offset: int


class UnreadCount(BaseModel):
    unread_count: int


def visible(actor_id: UUID):
    member = select(ContractParticipant.id).where(
        ContractParticipant.contract_id == Event.contract_id,
        ContractParticipant.user_id == actor_id,
    ).exists()
    return Event.recipient_user_id == actor_id, member


def card(event: Event, read_at: datetime | None) -> Notification:
    title, message = TEMPLATES[event.event_type]
    target_type, target_id = event.aggregate_type, event.aggregate_id
    if event.event_type == EventType.INVITATION_ACCEPTED:
        target_type, target_id = "CONTRACT", event.contract_id
    elif event.event_type == EventType.CHECKOUT_REMINDER:
        target_type, target_id = "CHECKOUT", event.contract_id
    path = PATHS[target_type].format(object_id=target_id)
    return Notification(
        id=event.id, event_type=event.event_type, title=title, message=message,
        created_at=event.created_at, read_at=read_at,
        target=Target(
            type=target_type, contract_id=event.contract_id, object_id=target_id,
            path=f"/api/v1/contracts/{event.contract_id}{path}",
        ),
    )


@router.get("/")
def inbox(db: Db, actor: Actor, limit: Limit = 20, offset: Offset = 0) -> Page:
    query = select(Event, Card.read_at).join(Card, Card.id == Event.id).where(*visible(actor.id))
    total = db.scalar(select(func.count()).select_from(query.subquery()))
    rows = db.execute(query.order_by(Event.created_at.desc(), Event.id.desc())
                      .offset(offset).limit(limit))
    return Page(items=[card(event, read_at) for event, read_at in rows],
                total=total, limit=limit, offset=offset)


@router.get("/unread-count")
def unread_count(db: Db, actor: Actor) -> UnreadCount:
    count = db.scalar(select(func.count()).select_from(Card).join(Event, Event.id == Card.id)
                      .where(*visible(actor.id), Card.read_at.is_(None)))
    return UnreadCount(unread_count=count)


@router.post("/read-all", status_code=204)
def read_all(db: Db, actor: Actor) -> Response:
    ids = select(Event.id).where(*visible(actor.id))
    db.execute(update(Card).where(Card.id.in_(ids), Card.read_at.is_(None))
               .values(read_at=func.clock_timestamp()))
    db.commit()
    return Response(status_code=204)


@router.post("/{notification_id}/read", status_code=204)
def read_one(notification_id: UUID, db: Db, actor: Actor) -> Response:
    ids = select(Event.id).where(Event.id == notification_id, *visible(actor.id))
    updated = db.scalar(update(Card).where(Card.id == ids.scalar_subquery())
                        .values(read_at=func.coalesce(Card.read_at, func.clock_timestamp()))
                        .returning(Card.id))
    if updated is None:
        raise NotFoundError()
    db.commit()
    return Response(status_code=204)
