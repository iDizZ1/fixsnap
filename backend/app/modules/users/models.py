from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.db.mixins import TimestampMixin, UUIDMixin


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
