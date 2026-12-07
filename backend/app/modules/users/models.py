from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import CheckConstraint, DateTime, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.db.mixins import TimestampMixin, UUIDMixin

if TYPE_CHECKING:
    from app.modules.contracts.models import Contract, ContractParticipant
    from app.modules.inventory.models import InventoryItem, InventoryRoom
    from app.modules.properties.models import Property


class User(UUIDMixin, TimestampMixin, Base):
    """Аккаунт с подтверждённым номером. Роль хранится в договоре."""

    __tablename__ = "users"
    __table_args__ = (
        UniqueConstraint("phone_e164"),
        CheckConstraint("phone_e164 ~ '^[+][1-9][0-9]{1,14}$'", name="phone_format"),
    )

    phone_e164: Mapped[str] = mapped_column(String(16), nullable=False)
    phone_verified_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    full_name: Mapped[str | None] = mapped_column(Text)
    email: Mapped[str | None] = mapped_column(Text)
    deactivated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    managed_properties: Mapped[list[Property]] = relationship(
        back_populates="manager", passive_deletes="all",
    )
    created_contracts: Mapped[list[Contract]] = relationship(
        back_populates="created_by", passive_deletes="all",
    )
    contract_participations: Mapped[list[ContractParticipant]] = relationship(
        back_populates="user", passive_deletes="all",
    )
    created_rooms: Mapped[list[InventoryRoom]] = relationship(
        back_populates="created_by", passive_deletes="all",
    )
    created_items: Mapped[list[InventoryItem]] = relationship(
        back_populates="created_by", passive_deletes="all",
    )
