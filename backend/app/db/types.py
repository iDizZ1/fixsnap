from enum import StrEnum

from sqlalchemy import Enum


def enum_type(enum_class: type[StrEnum], *, name: str, length: int | None = None) -> Enum:
    """Храним строковые значения перечисления с ограничением CHECK в БД."""
    return Enum(
        enum_class,
        name=name,
        native_enum=False,
        create_constraint=True,
        validate_strings=True,
        values_callable=lambda members: [member.value for member in members],
        **({"length": length} if length is not None else {}),
    )
