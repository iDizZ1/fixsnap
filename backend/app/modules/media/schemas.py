import re
from datetime import UTC, datetime
from decimal import Decimal
from hashlib import sha256
from json import dumps
from typing import Annotated
from unicodedata import category
from uuid import UUID

from pydantic import (
    AwareDatetime,
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    field_validator,
    model_validator,
)

from app.modules.inventory.schemas import Revision, RevisionResult
from app.modules.media.enums import PhotoSource, TargetKind

_LATITUDE = Annotated[Decimal, Field(ge=-90, le=90, allow_inf_nan=False)]
_LONGITUDE = Annotated[Decimal, Field(ge=-180, le=180, allow_inf_nan=False)]
_DATE_PREFIX = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}[Tt]")
_REVISION_TEXT = re.compile(r"[0-9]{1,19}")


def _to_utc(value: datetime) -> datetime:
    try:
        return value.astimezone(UTC)
    except OverflowError:
        raise ValueError("Дата вне диапазона UTC") from None


class CommonUploadFields(BaseModel):
    model_config = ConfigDict(extra="forbid")

    client_upload_id: UUID
    source: PhotoSource
    captured_at: AwareDatetime | None = None
    angle_key: Annotated[str, StringConstraints(strip_whitespace=True, max_length=64)] | None = (
        None
    )

    @field_validator("captured_at", mode="before")
    @classmethod
    def require_iso_timestamp(cls, value: object) -> object:
        if isinstance(value, str) and not _DATE_PREFIX.match(value):
            raise ValueError("Укажите дату и время с часовым поясом")
        return value

    @field_validator("captured_at")
    @classmethod
    def normalize_timestamp(cls, value: datetime | None) -> datetime | None:
        return _to_utc(value) if value is not None else None

    @field_validator("angle_key")
    @classmethod
    def validate_angle(cls, value: str | None) -> str | None:
        if value is not None and any(category(char) in {"Cc", "Cs"} for char in value):
            raise ValueError("Управляющие символы недопустимы")
        return value


class UploadFields(CommonUploadFields):
    expected_revision: Revision
    latitude: _LATITUDE | None = None
    longitude: _LONGITUDE | None = None

    @field_validator("expected_revision", mode="before")
    @classmethod
    def revision_from_form(cls, value: object) -> object:
        if isinstance(value, str) and _REVISION_TEXT.fullmatch(value):
            return int(value)
        return value

    @field_validator("latitude", "longitude")
    @classmethod
    def normalize_coordinate(cls, value: Decimal | None) -> Decimal | None:
        if value is None:
            return None
        if value.is_zero():
            return Decimal(0)
        # Убираем конечные нули без округления по текущему контексту Decimal.
        sign, digits, exponent = value.as_tuple()
        significant = len(digits)
        while digits[significant - 1] == 0:
            significant -= 1
        exponent += len(digits) - significant
        if exponent < -16383:
            raise ValueError("Координата вне диапазона точности")
        return Decimal((sign, digits[:significant], exponent))

    @model_validator(mode="after")
    def require_coordinate_pair(self) -> "UploadFields":
        if (self.latitude is None) != (self.longitude is None):
            raise ValueError("Укажите обе координаты")
        return self

    def fingerprint(
        self, contract_id: UUID, kind: TargetKind, target_id: UUID, image_sha256: str,
    ) -> str:
        canonical = self.model_dump(mode="json", exclude={"client_upload_id"})
        canonical.update(
            contract_id=str(contract_id), target_kind=kind.value,
            target_id=str(target_id), sha256=image_sha256,
        )
        encoded = dumps(canonical, sort_keys=True, separators=(",", ":"), allow_nan=False)
        return sha256(encoded.encode("utf-8")).hexdigest()


class PhotoMetadata(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    uploaded_by_user_id: UUID
    content_type: str
    size_bytes: int
    sha256: str
    width: int
    height: int
    source: PhotoSource
    captured_at: datetime | None
    received_at: datetime
    angle_key: str | None

    @field_validator("captured_at", "received_at")
    @classmethod
    def normalize_timestamp(cls, value: datetime | None) -> datetime | None:
        return _to_utc(value) if value is not None else None


class PhotoDetails(PhotoMetadata):
    inventory_room_id: UUID | None
    inventory_item_id: UUID | None


class UploadResult(RevisionResult):
    photo: PhotoDetails


class DeleteResult(RevisionResult):
    id: UUID


class PhotoList(RevisionResult):
    items: list[PhotoDetails]
    total: int
    limit: int
    offset: int
