"""Одна согласованная версия выезда под корневой блокировкой."""

from datetime import date, timedelta
from uuid import UUID, uuid4
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from sqlalchemy import func, select

from app.core.exceptions import (
    BusinessValidationError,
    ConflictError,
    InvalidStateError,
    NotFoundError,
    ServiceUnavailableError,
)
from app.modules.acts import repository, service
from app.modules.acts.exceptions import ActFrozenError
from app.modules.acts.models import Act
from app.modules.checkout.config import settings
from app.modules.checkout.models import (
    Checkout,
    CheckoutEvent,
    CheckoutFinding,
    CheckoutPhoto,
    CheckoutTask,
)
from app.modules.inspections import baseline
from app.modules.inventory.schemas import MAX_REVISION
from app.modules.media.exceptions import MediaQuotaError


class NotReady(ConflictError):
    code = "CHECKOUT_NOT_READY"
    default_message = "Осмотр не завершён"


class NotAvailable(ConflictError):
    code = "CHECKOUT_NOT_AVAILABLE"
    default_message = "Срок начала осмотра ещё не наступил"


class VersionConflict(ConflictError):
    code = "CHECKOUT_VERSION_CONFLICT"
    default_message = "Обновите данные выезда"


def require(condition):
    if not condition:
        raise InvalidStateError()


def lookup(rows, key):
    if key not in rows:
        raise NotFoundError()
    return rows[key]


def window(planned):
    if planned.toordinal() <= 3:
        raise BusinessValidationError("Некорректная дата выезда")
    return planned - timedelta(days=3)


class State:
    def __init__(self, db, ctx):
        self.db, self.ctx = db, ctx
        contract = ctx.contract
        self.cid, self.actor, self.role = contract.id, ctx.actor_id, ctx.role
        self.lifecycle = contract.lifecycle_status
        require(self.lifecycle in ("ACTIVE", "CHECKOUT", "ARCHIVED"))
        require(ctx.inventory.status == "LOCKED")
        self.obj = db.scalar(select(Checkout).where(Checkout.contract_id == contract.id)
                             .with_for_update().execution_options(populate_existing=True))
        self.base, self.people = baseline.signed(db, ctx.inventory)
        self.terms = self.base.snapshot["contract"]
        baseline.require(self.terms["deposit_minor"] is not None
                         and self.terms["deposit_minor"] == contract.deposit_minor
                         and self.terms["currency"] == contract.currency == "RUB")
        self.now = db.scalar(select(func.clock_timestamp()))
        try:
            self.zone = self.base.snapshot["property"]["timezone"]
            self.today = self.now.astimezone(ZoneInfo(self.zone)).date()
            self.end = date.fromisoformat(self.terms["ends_on"])
        except (ZoneInfoNotFoundError, ValueError, KeyError):
            raise ServiceUnavailableError() from None
        obj = self.obj
        if obj:
            baseline.require(obj.move_in_revision_id == self.base.id
                             and obj.original_ends_on == self.end and obj.timezone == self.zone)
        if self.lifecycle != "ACTIVE":
            baseline.require(obj and (obj.status == "COMPLETED") == (self.lifecycle == "ARCHIVED"))
        self.planned = obj.planned_checkout_on if obj else self.end
        self.act = db.scalar(select(Act).where(Act.contract_id == contract.id,
                                              Act.kind == "MOVE_OUT"))
        self.rev = repository.current_revision(db, self.act.id) if self.act else None
        self.frozen = bool(self.rev and service.active_signatures(db, self.rev))
        self.tasks = self.rows(CheckoutTask, CheckoutTask.sort_order)
        self.photos = self.rows(CheckoutPhoto, CheckoutPhoto.received_at)
        self.current = {p.task_id: p for p in self.photos.values()
                        if not p.finding_id and not p.superseded_at}
        self.findings = self.rows(CheckoutFinding, CheckoutFinding.task_id)

    def rows(self, model, order):
        if not self.obj:
            return {}
        query = select(model).where(model.checkout_id == self.obj.id).order_by(order, model.id)
        return {row.id: row for row in self.db.scalars(query.execution_options(
            populate_existing=True,
        ))}

    def check(self, expected):
        version = self.obj.version if self.obj else 0
        if version != expected:
            raise VersionConflict(details={"current_version": version})
        require(version < MAX_REVISION and self.lifecycle != "ARCHIVED")
        if self.frozen:
            raise ActFrozenError()

    def record(self, action, payload, event_id=None, *, final=False):
        if not final and self.rev:
            if self.frozen:
                raise ActFrozenError()
            service.supersede(self.db, self.rev, self.now)
            self.rev = None
        self.obj.version += 1
        self.db.add(CheckoutEvent(
            id=event_id or uuid4(), checkout_id=self.obj.id, checkout_version=self.obj.version,
            actor_id=self.actor, event_type=action, payload=payload, occurred_at=self.now,
        ))

    def dates(self):
        return dict(original_ends_on=self.end, planned_checkout_on=self.planned,
                    available_from=window(self.planned), local_today=self.today, timezone=self.zone)

    def schedule(self, body, start):
        self.check(body.expected_version)
        require(self.lifecycle == "ACTIVE" and (not self.obj or self.obj.status == "SCHEDULED"))
        if start and self.today < window(self.planned):
            raise NotAvailable(details={k: str(v) for k, v in self.dates().items()})
        if not self.obj:
            self.obj = Checkout(
                id=uuid4(), contract_id=self.cid, move_in_revision_id=self.base.id,
                original_ends_on=self.end, planned_checkout_on=self.end, timezone=self.zone,
                status="SCHEDULED", submission_number=0, version=0,
            )
        obj = self.obj
        if not start:
            if body.planned_checkout_on < date.fromisoformat(self.terms["starts_on"]):
                raise BusinessValidationError("Дата раньше начала аренды")
            window(body.planned_checkout_on)
            payload = dict(previous=str(self.planned), **body.model_dump(mode="json"))
            self.planned = obj.planned_checkout_on = body.planned_checkout_on
        else:
            obj.started_at, obj.started_by_user_id = self.now, self.actor
            obj.status = "CAPTURING"
            self.ctx.contract.lifecycle_status = "CHECKOUT"
            review = self.base.snapshot["review"]
            rooms = {UUID(r["room_id"]) for r in review["rooms_snapshot"]}
            items = {UUID(i["item_id"]): i for i in review["items"]}
            targets = baseline.capture_targets(self.db, self.ctx.inventory, self.base, rooms)
            for index, (_, rid, info, iid, target, ref) in enumerate(targets):
                if index >= settings().max_tasks:
                    raise MediaQuotaError()
                task = CheckoutTask(
                    id=uuid4(), checkout_id=obj.id, room_id=rid, item_id=iid, sort_order=index,
                    kind="REFERENCE" if ref else "NO_BASELINE", reference_photo=ref,
                    target_snapshot=dict(target, room=info, item=items.get(iid)),
                    capture_generation=1,
                )
                self.tasks[task.id] = task
            baseline.require(self.tasks)
            payload = dict(task_count=len(self.tasks))
        self.db.add(obj)
        self.record("STARTED" if start else "RESCHEDULED", payload)
        self.db.flush([obj])
        self.db.add_all(self.tasks.values())


def load(db, actor, contract, owner=False):
    return State(db, repository.lock_context(db, contract, actor, owner_only=owner))
