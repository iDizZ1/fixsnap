from decimal import Decimal
from uuid import UUID

from sqlalchemy import CheckConstraint, ForeignKey, Numeric, SmallInteger, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.db.mixins import TimestampMixin, UUIDMixin


class Property(UUIDMixin, TimestampMixin, Base):
    """Квартира, для которой можно создавать новые договоры."""

    __tablename__ = "properties"
    __table_args__ = (
        CheckConstraint("btrim(city) <> ''", name="city_not_blank"),
        CheckConstraint("btrim(address_line) <> ''", name="address_not_blank"),
        CheckConstraint("area_m2 > 0", name="positive_area"),
        CheckConstraint("residential_room_count >= 0", name="nonnegative_room_count"),
        CheckConstraint("btrim(timezone) <> ''", name="timezone_not_blank"),
    )

    manager_user_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=False,
    )
    city: Mapped[str] = mapped_column(Text, nullable=False)
    address_line: Mapped[str] = mapped_column(Text, nullable=False)
    area_m2: Mapped[Decimal | None] = mapped_column(Numeric(8, 2))
    residential_room_count: Mapped[int | None] = mapped_column(SmallInteger)
    # Проверку имени часового пояса IANA выполняем в сервисе.
    timezone: Mapped[str] = mapped_column(Text, nullable=False)
