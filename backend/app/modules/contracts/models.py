from __future__ import annotations

from datetime import date, datetime
from typing import TYPE_CHECKING
from uuid import UUID

from sqlalchemy import (
    CHAR,
    BigInteger,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.db.mixins import TimestampMixin, UUIDMixin
from app.db.types import enum_type
from app.modules.contracts.enums import ContractRole, ContractStatus

if TYPE_CHECKING:
    from app.modules.inventory.models import Inventory
    from app.modules.properties.models import Property
    from app.modules.users.models import User


class Contract(UUIDMixin, TimestampMixin, Base):
    """Условия конкретной аренды квартиры."""

    __tablename__ = "contracts"
    __table_args__ = (
        Index("ix_contracts_property_created_at", "property_id", "created_at"),
        # Разрешаем готовить черновик следующей аренды заранее.
        Index(
            "uq_properties_current_contract",
            "property_id",
            unique=True,
            postgresql_where=text("lifecycle_status IN ('ACTIVE', 'CHECKOUT')"),
        ),
        CheckConstraint("ends_on > starts_on", name="date_order"),
        CheckConstraint("deposit_minor >= 0", name="nonnegative_deposit"),
        CheckConstraint("currency = 'RUB'", name="currency_rub"),
        CheckConstraint(
            "(lifecycle_status = 'ARCHIVED') = (archived_at IS NOT NULL)",
            name="archive_timestamp",
        ),
    )

    property_id: Mapped[UUID] = mapped_column(
        ForeignKey("properties.id", ondelete="RESTRICT"), nullable=False,
    )
    created_by_user_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=False, index=True,
    )
    starts_on: Mapped[date | None] = mapped_column(Date)
    ends_on: Mapped[date | None] = mapped_column(Date)
    # Сумма в копейках. NULL означает, что депозит ещё не указан.
    deposit_minor: Mapped[int | None] = mapped_column(BigInteger)
    currency: Mapped[str] = mapped_column(
        CHAR(3), default="RUB", server_default=text("'RUB'"), nullable=False,
    )
    lifecycle_status: Mapped[ContractStatus] = mapped_column(
        enum_type(ContractStatus, name="lifecycle_status"),
        default=ContractStatus.DRAFT,
        server_default=text("'DRAFT'"),
        nullable=False,
    )
    archived_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    property: Mapped[Property] = relationship(back_populates="contracts")
    created_by: Mapped[User] = relationship(back_populates="created_contracts")
    participants: Mapped[list[ContractParticipant]] = relationship(
        back_populates="contract", passive_deletes="all",
    )
    inventory: Mapped[Inventory | None] = relationship(
        back_populates="contract", passive_deletes="all",
    )


class ContractParticipant(UUIDMixin, Base):
    """Участник договора. В MVP по одному аккаунту на каждую роль."""

    __tablename__ = "contract_participants"
    __table_args__ = (
        UniqueConstraint("contract_id", "user_id"),
        UniqueConstraint("contract_id", "role"),
        Index("ix_contract_participants_user_contract", "user_id", "contract_id"),
    )

    contract_id: Mapped[UUID] = mapped_column(
        ForeignKey("contracts.id", ondelete="RESTRICT"), nullable=False,
    )
    user_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=False,
    )
    role: Mapped[ContractRole] = mapped_column(
        enum_type(ContractRole, name="role"), nullable=False,
    )
    joined_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False,
    )

    contract: Mapped[Contract] = relationship(back_populates="participants")
    user: Mapped[User] = relationship(back_populates="contract_participations")
