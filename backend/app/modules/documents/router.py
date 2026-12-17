"""Закрытые документы договора."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.modules.acts.enums import ActKind
from app.modules.auth.dependencies import get_current_user
from app.modules.documents import schemas, service
from app.modules.documents.config import DocumentSettings
from app.modules.documents.exceptions import NotReady, Unavailable
from app.modules.documents.storage import verified_copy
from app.modules.media.http import PhotoContentResponse
from app.modules.media.router import StorageFactory
from app.modules.users.models import User

Db = Annotated[Session, Depends(get_db)]
Actor = Annotated[User, Depends(get_current_user)]
router = APIRouter(prefix="/contracts/{contract_id}", tags=["Documents"])


@router.post("/acts/{revision_id}/documents", responses={202: {"model": schemas.Metadata}})
def ensure(
    contract_id: UUID, revision_id: UUID, body: schemas.Command,
    db: Db, actor: Actor, response: Response,
) -> schemas.Metadata:
    result = service.ensure(db, actor.id, contract_id, revision_id, body.template_version)
    if result.state not in {"READY", "FAILED"}:
        response.status_code = 202
        response.headers["Location"] = service.path(contract_id, result.id)
        response.headers["Retry-After"] = "2"
    return result


@router.get("/documents")
def documents(
    contract_id: UUID, db: Db, actor: Actor, kind: ActKind | None = None,
    act_revision_id: UUID | None = None, state: schemas.State | None = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> schemas.Page:
    return service.documents(db, actor.id, contract_id, kind, act_revision_id, state, limit, offset)


@router.get("/documents/{document_id}")
def metadata(contract_id: UUID, document_id: UUID, db: Db, actor: Actor) -> schemas.Metadata:
    return service.metadata(*service.get(db, actor.id, contract_id, document_id))


@router.get("/documents/{document_id}/content", response_class=Response,
            responses={200: {"content": {"application/pdf": {}}}})
def content(contract_id: UUID, document_id: UUID, db: Db, actor: Actor, storage: StorageFactory):
    doc, act, _, file = service.get(db, actor.id, contract_id, document_id)
    if doc.state != "READY":
        raise NotReady(details={"state": doc.state})
    key, size, digest = file.storage_key, file.expected_size_bytes, file.expected_sha256
    kind = act.kind.lower().replace("_", "-")
    db.rollback()
    try:
        stream = verified_copy(storage(), key, size, digest, DocumentSettings().max_pdf_bytes)
    except Exception:
        raise Unavailable() from None
    response = PhotoContentResponse(
        stream, media_id=document_id, size=size, expected_sha256=digest,
        content_type="application/pdf", extension="pdf",
    )
    response.headers["Content-Disposition"] = (
        f'attachment; filename="fixsnap-{kind}-{document_id}.pdf"'
    )
    return response
