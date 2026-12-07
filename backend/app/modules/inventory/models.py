from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING
from uuid import UUID

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.db.mixins import TimestampMixin, UUIDMixin
from app.db.types import enum_type
from app.modules.inventory.enums import InventoryStatus, ItemCondition

if TYPE_CHECKING:
    from app.modules.contracts.models import Contract
    from app.modules.users.models import User


class Inventory(UUIDMixin, TimestampMixin, Base):
    """Исходная опись договора. Ревизия нужна для контроля изменений."""

    __tablename__ = "inventories"
    __table_args__ = (
        UniqueConstraint("contract_id"),
        CheckConstraint("revision >= 1", name="positive_revision"),
        CheckConstraint(
            "(status = 'LOCKED') = (locked_at IS NOT NULL)", name="lock_timestamp",
        ),
    )

    contract_id: Mapped[UUID] = mapped_column(
        ForeignKey("contracts.id", ondelete="RESTRICT"), nullable=False,
    )
    status: Mapped[InventoryStatus] = mapped_column(
        enum_type(InventoryStatus, name="status"),
        default=InventoryStatus.DRAFT,
        server_default=text("'DRAFT'"),
        nullable=False,
    )
    revision: Mapped[int] = mapped_column(
        BigInteger, default=1, server_default=text("1"), nullable=False,
    )
    locked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    contract: Mapped[Contract] = relationship(back_populates="inventory")
    rooms: Mapped[list[InventoryRoom]] = relationship(
        back_populates="inventory",
        order_by=lambda: (InventoryRoom.sort_order, InventoryRoom.id),
        passive_deletes="all",
    )
    # Запись предметов выполняется через комнату, чтобы не было двух путей записи FK.
    items: Mapped[list[InventoryItem]] = relationship(
        back_populates="inventory", viewonly=True,
    )


class InventoryRoom(UUIDMixin, TimestampMixin, Base):
    """Помещение в описи конкретного договора."""

    __tablename__ = "inventory_rooms"
    __table_args__ = (
        # Составной ключ нужен для проверки принадлежности предмета описи.
        UniqueConstraint("id", "inventory_id"),
        Index("ix_inventory_rooms_inventory_order", "inventory_id", "sort_order", "id"),
        CheckConstraint("btrim(name) <> ''", name="name_not_blank"),
        CheckConstraint("sort_order >= 0", name="nonnegative_sort_order"),
    )

    inventory_id: Mapped[UUID] = mapped_column(
        ForeignKey("inventories.id", ondelete="RESTRICT"), nullable=False,
    )
    name: Mapped[str] = mapped_column(Text, nullable=False)
    kind: Mapped[str | None] = mapped_column(Text)
    sort_order: Mapped[int] = mapped_column(
        Integer, default=0, server_default=text("0"), nullable=False,
    )
    created_by_user_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=False, index=True,
    )

    inventory: Mapped[Inventory] = relationship(back_populates="rooms")
    created_by: Mapped[User] = relationship(back_populates="created_rooms")
    items: Mapped[list[InventoryItem]] = relationship(
        back_populates="room",
        order_by=lambda: (InventoryItem.sort_order, InventoryItem.id),
        passive_deletes="all",
    )


class InventoryItem(UUIDMixin, TimestampMixin, Base):
    """Предмет в комнате. Состояние можно не заполнять в черновике."""

    __tablename__ = "inventory_items"
    __table_args__ = (
        ForeignKeyConstraint(
            ["room_id", "inventory_id"],
            ["inventory_rooms.id", "inventory_rooms.inventory_id"],
            ondelete="RESTRICT",
        ),
        Index("ix_inventory_items_room_order", "room_id", "sort_order", "id"),
        CheckConstraint("btrim(name) <> ''", name="name_not_blank"),
        CheckConstraint("sort_order >= 0", name="nonnegative_sort_order"),
    )

    inventory_id: Mapped[UUID] = mapped_column(
        ForeignKey("inventories.id", ondelete="RESTRICT"), nullable=False, index=True,
    )
    room_id: Mapped[UUID] = mapped_column(nullable=False)
    name: Mapped[str] = mapped_column(Text, nullable=False)
    category: Mapped[str | None] = mapped_column(Text)
    condition: Mapped[ItemCondition | None] = mapped_column(
        enum_type(ItemCondition, name="condition"),
    )
    description: Mapped[str | None] = mapped_column(Text)
    created_by_user_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=False, index=True,
    )
    sort_order: Mapped[int] = mapped_column(
        Integer, default=0, server_default=text("0"), nullable=False,
    )

    room: Mapped[InventoryRoom] = relationship(back_populates="items")
    inventory: Mapped[Inventory] = relationship(back_populates="items", viewonly=True)
    created_by: Mapped[User] = relationship(back_populates="created_items")
