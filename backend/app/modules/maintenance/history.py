"""Авторизованные проекции для карточек, осмотров и выезда без фиксации транзакции."""

from uuid import UUID

from sqlalchemy import func, select, true
from sqlalchemy.orm import Session

from app.modules.inspections.models import Inspection
from app.modules.inventory.models import InventoryItem, InventoryRoom
from app.modules.maintenance import repository as repo
from app.modules.maintenance import schemas as dto
from app.modules.maintenance.enums import MaintenanceStatus, Phase
from app.modules.maintenance.models import ItemObservation, MaintenanceEvent, MaintenancePhoto
from app.modules.maintenance.models import MaintenanceRequest as Ticket
from app.modules.maintenance.service import available


def _page(db, query, params, time_field, descending=False):
    # Общий снимок для total и страницы, включая offset за последней записью.
    rows = query.cte()
    order = (rows.c[time_field], rows.c.id)
    if descending:
        order = tuple(col.desc() for col in order)
    page = select(rows, func.row_number().over(order_by=order).label("position")).order_by(
        *order,
    ).limit(params.limit).offset(params.offset).subquery()
    count = select(func.count().label("total")).select_from(rows).subquery()
    result = db.execute(
        select(count, page).select_from(count.outerjoin(page, true())).order_by(page.c.position),
    ).mappings().all()
    return dict(limit=params.limit, offset=params.offset, total=result[0]["total"],
                items=[dict(row) for row in result if row["id"] is not None])


def list_requests(db: Session, actor: UUID, contract: UUID, filters: dto.Filters):
    ctx = repo.access(db, actor, contract)

    def count(phase):
        return select(func.count()).select_from(MaintenancePhoto).where(
            MaintenancePhoto.request_id == Ticket.id, MaintenancePhoto.phase == phase,
        ).correlate(Ticket).scalar_subquery()

    query = (
        repo.visible(actor).where(InventoryItem.inventory_id == ctx.inventory_id)
        .join(InventoryRoom, InventoryRoom.id == InventoryItem.room_id)
        .add_columns(
            InventoryItem.room_id.label("inventory_room_id"), InventoryItem.name.label("item_name"),
            InventoryItem.condition.label("original_condition"),
            InventoryRoom.name.label("room_name"),
            count(Phase.BEFORE).label("before_photo_count"),
            count(Phase.AFTER).label("after_photo_count"),
        )
    )
    if filters.inventory_item_id:
        repo.item_context(db, ctx, filters.inventory_item_id)
        query = query.where(Ticket.inventory_item_id == filters.inventory_item_id)
    if filters.status:
        query = query.where(Ticket.status == filters.status)
    if filters.is_urgent is not None:
        query = query.where(Ticket.is_urgent == filters.is_urgent)
    result = _page(db, query, filters, "created_at", descending=True)
    for row in result["items"]:
        ticket = Ticket(**{c.name: row[c.name] for c in Ticket.__table__.columns})
        actions = available(ctx, ticket, row["before_photo_count"], row["after_photo_count"])
        row.update(contract_id=contract, allowed_actions=actions.actions,
                   repair_options=actions.options, owner_responses=actions.responses)
    return dto.Page[dto.Summary](**result)


def list_item_observations(db: Session, actor: UUID, contract: UUID, item_id: UUID,
                           params: dto.Pagination) -> dto.ItemHistory:
    ctx = repo.access(db, actor, contract)
    item = repo.item_context(db, ctx, item_id)
    query = select(ItemObservation).outerjoin(
        Ticket, Ticket.id == ItemObservation.maintenance_request_id,
    ).where(
        ItemObservation.inventory_item_id == item_id,
        ((Ticket.move_in_revision_id == item.move_in_revision_id)
         & Ticket.submitted_at.is_not(None))
        | ItemObservation.move_out_revision_id.is_not(None)
        | ItemObservation.inspection_id.in_(select(Inspection.id).where(
            Inspection.contract_id == contract, Inspection.status == "COMPLETED",
            Inspection.move_in_revision_id == item.move_in_revision_id,
        )),
    )
    return dto.ItemHistory(**item.model_dump(), **_page(db, query, params, "observed_at"))


def get_maintenance_history(db: Session, actor: UUID, contract: UUID, params: dto.Pagination,
                            request_id: UUID | None = None) -> dto.Page[dto.Event]:
    ctx = repo.access(db, actor, contract)
    query = (
        select(MaintenanceEvent, Ticket.inventory_item_id)
        .join(Ticket, Ticket.id == MaintenanceEvent.request_id)
        .join(InventoryItem, InventoryItem.id == Ticket.inventory_item_id)
        .where(InventoryItem.inventory_id == ctx.inventory_id)
    )
    private = False
    if request_id is not None:
        ticket = repo.get_ticket(db, actor, contract, request_id)
        private = ticket.created_by_user_id == actor
        query = query.where(Ticket.id == request_id)
    if not private:
        query = query.where(
            Ticket.submitted_at.is_not(None),
            MaintenanceEvent.to_status.not_in(
                (MaintenanceStatus.DRAFT, MaintenanceStatus.CANCELLED),
            ),
        )
    return dto.Page[dto.Event](**_page(db, query, params, "created_at"))
