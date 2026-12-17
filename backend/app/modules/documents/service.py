"""Доступ участников к документам конкретного договора."""

from sqlalchemy import func, select, true

from app.core.exceptions import NotFoundError
from app.modules.acts.models import Act, ActRevision
from app.modules.contracts.permissions import get_contract_participant
from app.modules.documents import schemas
from app.modules.documents.models import ActDocument as Doc
from app.modules.documents.models import DocumentStorageAttempt as Attempt
from app.modules.documents.sources import enqueue_signed_act


def authorize(db, actor, cid):
    if not get_contract_participant(db, cid, actor):
        raise NotFoundError()


def query(cid):
    return (select(Doc, Act, ActRevision.revision_number, Attempt)
            .select_from(Doc).join(ActRevision, Doc.act_revision_id == ActRevision.id)
            .join(Act, Act.id == ActRevision.act_id)
            .outerjoin(Attempt, Attempt.id == Doc.final_attempt_id)
            .where(Act.contract_id == cid))


def get(db, actor, cid, uid):
    authorize(db, actor, cid)
    row = db.execute(query(cid).where(Doc.id == uid)).one_or_none()
    if not row:
        raise NotFoundError()
    return row


def path(cid, uid):
    return f"/api/v1/contracts/{cid}/documents/{uid}"


def metadata(doc, act, number, file):
    failure = None
    if doc.last_error_code:
        message = ("Не удалось подтвердить сохранение файла"
                   if doc.last_error_code == "WRITE_UNCONFIRMED"
                   else "Не удалось подготовить документ")
        failure = schemas.Failure(code=doc.last_error_code, message=message)
    return schemas.Metadata(
        id=doc.id, contract_id=act.contract_id, act_id=act.id,
        act_revision_id=doc.act_revision_id, kind=act.kind, revision_number=number,
        template_version=doc.template_version, locale=doc.locale, state=doc.state,
        source_snapshot_sha256=doc.source_snapshot_sha256,
        created_at=doc.created_at, ready_at=doc.ready_at,
        pdf_sha256=file.expected_sha256 if file else None,
        size_bytes=file.expected_size_bytes if file else None,
        page_count=file.page_count if file else None,
        content_url=path(act.contract_id, doc.id) + "/content" if file else None,
        next_attempt_at=doc.available_at if doc.state == "RETRY_WAIT" else None,
        failure=failure,
    )


def ensure(db, actor, cid, rid, version):
    try:
        authorize(db, actor, cid)
        if not db.scalar(select(ActRevision.id).join(Act, Act.id == ActRevision.act_id)
                         .where(Act.contract_id == cid, ActRevision.id == rid)):
            raise NotFoundError()
        doc = enqueue_signed_act(db, rid, version)
        result = metadata(*db.execute(query(cid).where(Doc.id == doc.id)).one())
        db.commit()
        return result
    except Exception:
        db.rollback()
        raise


def documents(db, actor, cid, kind, rid, state, limit, offset):
    authorize(db, actor, cid)
    base = query(cid).with_only_columns(Doc.id, Doc.created_at)
    for column, value in ((Act.kind, kind), (Doc.act_revision_id, rid), (Doc.state, state)):
        if value is not None:
            base = base.where(column == value)
    filtered = base.cte()
    order = filtered.c.created_at.desc(), filtered.c.id.desc()
    page = select(filtered.c.id).order_by(*order).limit(limit).offset(offset).subquery()
    count = select(func.count().label("total")).select_from(filtered).subquery()
    rows = db.execute(
        select(count.c.total, Doc, Act, ActRevision.revision_number, Attempt)
        .select_from(count).outerjoin(page, true()).outerjoin(Doc, Doc.id == page.c.id)
        .outerjoin(ActRevision, ActRevision.id == Doc.act_revision_id)
        .outerjoin(Act, Act.id == ActRevision.act_id)
        .outerjoin(Attempt, Attempt.id == Doc.final_attempt_id)
        .order_by(Doc.created_at.desc(), Doc.id.desc())
    ).all()
    return schemas.Page(items=[metadata(*r[1:]) for r in rows if r[1]],
                        total=rows[0][0], limit=limit, offset=offset)
