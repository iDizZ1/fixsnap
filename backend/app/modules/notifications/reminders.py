"""Напоминания по календарю квартиры и зафиксированным условиям заезда."""

import logging
from datetime import date
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from sqlalchemy import func, select

from app.modules.acts.models import Act, ActRevision
from app.modules.checkout.models import Checkout
from app.modules.checkout.state import window
from app.modules.contracts.models import Contract
from app.modules.notifications.events import EventType, publish

logger = logging.getLogger(__name__)


def due_key(db, contract_id, now):
    row = db.execute(
        select(ActRevision.snapshot, Checkout.planned_checkout_on)
        .join(Act, Act.id == ActRevision.act_id)
        .join(Contract, Contract.id == Act.contract_id)
        .outerjoin(Checkout, Checkout.contract_id == Contract.id)
        .where(Contract.id == contract_id, Contract.lifecycle_status == "ACTIVE",
               Act.kind == "MOVE_IN", ActRevision.state == "SIGNED"),
    ).one_or_none()
    if row is None:
        return None
    snapshot, planned = row
    try:
        planned = planned or date.fromisoformat(snapshot["contract"]["ends_on"])
        today = now.astimezone(ZoneInfo(snapshot["property"]["timezone"])).date()
        if planned.toordinal() > 3:
            first_day = window(planned)
            if first_day <= today <= planned:
                return f"{contract_id}:{first_day.isoformat()}"
    except (KeyError, TypeError, ValueError, ZoneInfoNotFoundError):
        logger.warning("Некорректный календарь выезда договора %s", contract_id)
    return None


def enqueue_due_batch(factory, batch_size, cursor=None):
    created = 0
    with factory.begin() as db:
        query = (select(Contract.id).where(Contract.lifecycle_status == "ACTIVE")
                 .order_by(Contract.id).limit(batch_size))
        if cursor is not None:
            query = query.where(Contract.id > cursor)
        ids = list(db.scalars(query))
        now = db.scalar(select(func.clock_timestamp()))
        for contract_id in ids:
            # Предварительная проверка сокращает число блокировок вне окна выезда.
            if due_key(db, contract_id, now) is None:
                continue
            db.execute(select(Contract.id).where(Contract.id == contract_id).with_for_update())
            key = due_key(db, contract_id, db.scalar(select(func.clock_timestamp())))
            if key is not None:
                created += publish(
                    db, EventType.CHECKOUT_REMINDER, contract_id, contract_id, key=key,
                )
    return created, ids[-1] if len(ids) == batch_size else None


def enqueue_due(factory, batch_size=100):
    cursor = None
    created = 0
    while True:
        count, cursor = enqueue_due_batch(factory, batch_size, cursor)
        created += count
        if cursor is None:
            return created