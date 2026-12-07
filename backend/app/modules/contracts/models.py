from datetime import date, datetime
from uuid import UUID

from sqlalchemy import (
    BigInteger,
    CHAR,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.db.mixins import TimestampMixin, UUIDMixin
from app.db.types import enum_type
from app.modules.contracts.enums import ContractRole, ContractStatus


class Contract(UUIDMixin, TimestampMixin, Base):
    """Условия конкретной аренды квартиры."""

    __tablename__ = "contracts"
    __table_args__ = (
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
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=False,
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


class ContractParticipant(UUIDMixin, Base):
    """Участник договора. В MVP по одному аккаунту на каждую роль."""

    __tablename__ = "contract_participants"
    __table_args__ = (
        UniqueConstraint("contract_id", "user_id"),
        UniqueConstraint("contract_id", "role"),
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
