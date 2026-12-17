"""Закрываем только подтверждённые отказы без записи объекта."""

from datetime import timedelta
from uuid import uuid4

from sqlalchemy import func, select

from app.modules.documents.models import ActDocument as Document
from app.modules.documents.models import DocumentStorageAttempt as Attempt
from app.modules.documents.repository import clock


def cleanup(factory, cfg, limit, apply=False):
    now = func.clock_timestamp()
    query = select(Attempt.document_id, Attempt.id).join(
        Document, Document.id == Attempt.document_id,
    ).where(
        Attempt.state == "ABANDONED", Attempt.write_outcome == "REJECTED",
        Attempt.next_cleanup_at <= now,
        Attempt.cleanup_lease_until.is_(None) | (Attempt.cleanup_lease_until <= now),
        Document.final_attempt_id.is_distinct_from(Attempt.id),
        Document.lease_until.is_(None) | (Document.lease_until <= now),
    ).order_by(Attempt.next_cleanup_at, Attempt.id)
    with factory() as db:
        rows = db.execute(query.limit(limit)).all()
    count = 0
    for uid, aid in rows:
        token = uuid4()
        with factory.begin() as db:
            db.get(Document, uid, with_for_update=True)
            row = db.get(Attempt, aid, with_for_update=True)
            if (not db.scalar(query.where(Attempt.id == aid))
                    or row.storage_key != f"documents/{uid.hex}/{aid.hex}.pdf"):
                continue
            count += 1
            if not apply:
                continue
            row.cleanup_claim_token = token
            row.cleanup_lease_until = clock(db) + timedelta(seconds=cfg.cleanup_lease_seconds)
            row.cleanup_attempts += 1
        # REJECTED гарантирует отсутствие записи. Удалять объект по ключу опасно.
        with factory.begin() as db:
            doc = db.get(Document, uid, with_for_update=True)
            row = db.get(Attempt, aid, with_for_update=True)
            if (row.cleanup_claim_token == token and row.cleanup_lease_until > clock(db)
                    and row.state == "ABANDONED" and row.write_outcome == "REJECTED"
                    and doc.final_attempt_id != aid):
                row.state, row.deleted_at = "DELETED", clock(db)
                row.cleanup_claim_token = row.cleanup_lease_until = row.next_cleanup_at = None
    return count
