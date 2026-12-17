from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict

from app.modules.acts.enums import ActKind

State = Literal["QUEUED", "PROCESSING", "RETRY_WAIT", "READY", "FAILED"]


class Command(BaseModel):
    model_config = ConfigDict(extra="forbid")
    template_version: str


class Failure(BaseModel):
    code: str
    message: str


class Metadata(BaseModel):
    id: UUID
    contract_id: UUID
    act_id: UUID
    act_revision_id: UUID
    kind: ActKind
    revision_number: int
    template_version: str
    locale: str
    state: State
    source_snapshot_sha256: str
    created_at: datetime
    ready_at: datetime | None
    pdf_sha256: str | None
    size_bytes: int | None
    page_count: int | None
    content_url: str | None
    next_attempt_at: datetime | None
    failure: Failure | None


class Page(BaseModel):
    items: list[Metadata]
    total: int
    limit: int
    offset: int
