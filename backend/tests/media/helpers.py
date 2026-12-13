from datetime import datetime
from hashlib import sha256
from io import BytesIO
from uuid import UUID, uuid4

from PIL import Image
from sqlalchemy import func, select

from app.integrations.storage.local import LocalStorageProvider
from app.modules.media.config import KEY_PREFIX
from app.modules.media.enums import TargetKind, UploadState, WriteOutcome
from app.modules.media.models import MediaUpload
from app.modules.media.repository import Target
from app.modules.media.schemas import UploadFields
from app.modules.media.service import UploadRequest

BASE = "/api/v1"


def inventory_path(contract_id: UUID) -> str:
    return f"{BASE}/contracts/{contract_id}/inventory"


def target_path(target: Target) -> str:
    folder = "rooms" if target.kind == TargetKind.ROOM else "items"
    return f"{inventory_path(target.contract_id)}/{folder}/{target.id}/photos"


def jpeg(color: str = "green") -> bytes:
    stream = BytesIO()
    Image.new("RGB", (20, 10), color).save(stream, "JPEG")
    return stream.getvalue()


def make_upload_request(
    actor_id: UUID, target: Target, *, revision: int = 1, client_id: UUID | None = None,
) -> UploadRequest:
    return UploadRequest(actor_id, target, UploadFields(
        client_upload_id=client_id or uuid4(), expected_revision=revision, source="CAMERA",
    ))


def journal(db, client_id: UUID) -> MediaUpload:
    return db.scalars(select(MediaUpload).where(
        MediaUpload.client_upload_id == client_id,
    )).one()


def add_attempt(
    db, request: UploadRequest, data: bytes, *, state=UploadState.PENDING,
    outcome=WriteOutcome.UNCONFIRMED, due: datetime | None = None,
) -> MediaUpload:
    target = request.target
    now = due if due is not None else db.scalar(select(func.clock_timestamp()))
    digest = sha256(data).hexdigest()
    entry = MediaUpload(
        actor_id=request.actor_id, contract_id=target.contract_id, target_kind=target.kind,
        target_id=target.id, client_upload_id=request.client_id,
        request_hash=request.fields.fingerprint(target.contract_id, target.kind, target.id, digest),
        storage_key=f"{KEY_PREFIX}{uuid4().hex}.jpg", media_id=uuid4(), attempt_token=uuid4(),
        expected_sha256=digest, reserved_size_bytes=len(data), state=state, write_outcome=outcome,
        lease_until=now if state == UploadState.PENDING else None,
        next_cleanup_at=now if state == UploadState.CLEANUP_PENDING else None,
    )
    db.add(entry)
    db.flush()
    return entry


class RecordingStorage(LocalStorageProvider):
    def __init__(self, root) -> None:
        super().__init__(root)
        self.put_keys: list[str] = []
        self.opened_streams = []
        self.delete_keys: list[str] = []

    def put(self, key, source, *, content_type, max_bytes):
        self.put_keys.append(key)
        return super().put(key, source, content_type=content_type, max_bytes=max_bytes)

    def open(self, key):
        stream = super().open(key)
        self.opened_streams.append(stream)
        return stream

    def delete(self, key):
        self.delete_keys.append(key)
        return super().delete(key)
