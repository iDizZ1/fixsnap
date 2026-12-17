"""Обслуживание очереди документов. По умолчанию данные не изменяются."""

import argparse
from collections import Counter
from uuid import UUID

from sqlalchemy import func, select

from app.core.exceptions import AppError
from app.db.session import get_session_factory
from app.modules.acts.models import ActRevision
from app.modules.documents.cleanup import cleanup
from app.modules.documents.config import DocumentSettings
from app.modules.documents.models import ActDocument as Doc
from app.modules.documents.models import DocumentStorageAttempt as Attempt
from app.modules.documents.repository import clock
from app.modules.documents.sources import checked_snapshot, enqueue_signed_act
from app.modules.documents.templates import TEMPLATES


def backfill(factory, limit, apply=False, kind=None, version=None, after_id=None):
    counts = Counter()
    for template, (source, _) in TEMPLATES.items():
        if (kind and source != kind) or (version and version != template):
            continue
        query = select(ActRevision.id).where(
            ActRevision.kind == source, ActRevision.state == "SIGNED",
            ~select(Doc.id).where(Doc.act_revision_id == ActRevision.id,
                                  Doc.template_version == template).exists(),
        ).order_by(ActRevision.id)
        if after_id:
            query = query.where(ActRevision.id > after_id)
        with factory() as db:
            ids = db.scalars(query.limit(limit - counts["scanned"])).all()
        for rid in ids:
            counts["scanned"] += 1
            try:
                with factory.begin() as db:
                    existing = enqueue_signed_act(db, rid, template, dry_run=True)
                    if not existing and apply:
                        enqueue_signed_act(db, rid, template)
                status = "existing" if existing else "created" if apply else "missing"
            except (AppError, KeyError, ValueError, TypeError):
                status = "failed"
            counts[status] += 1
            print(rid, template, status)
    return counts


def retry(factory, uid, cfg):
    with factory.begin() as db:
        doc = db.get(Doc, uid, with_for_update=True)
        if (not doc or doc.state != "FAILED" or doc.retry_cycle >= cfg.max_manual_retry_cycles
                or doc.last_error_code in {"SOURCE_INVALID", "KEY_CONFLICT", "ASSET_MISMATCH"}
                or db.scalar(select(Attempt.id).where(
                    Attempt.document_id == uid, Attempt.state == "BLOCKED"))):
            return False
        try:
            checked_snapshot(db, doc)
        except (AppError, KeyError, ValueError, TypeError):
            return False
        doc.retry_cycle += 1
        doc.generation_cycle_attempts = doc.reconcile_cycle_attempts = 0
        doc.failed_at = doc.last_error_code = None
        doc.state, doc.available_at = "QUEUED", clock(db)
        return True


def stats(factory):
    with factory() as db:
        counts = dict(db.execute(select(Doc.state, func.count()).group_by(Doc.state)).all())
        counts["BLOCKED"] = db.scalar(select(func.count()).select_from(Attempt).where(
            Attempt.state == "BLOCKED"))
        counts["oldest_seconds"] = db.scalar(select(func.extract(
            "epoch", func.clock_timestamp() - func.min(Doc.created_at),
        )).where(Doc.state.in_(["QUEUED", "RETRY_WAIT"]))) or 0
        return counts


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    fill = commands.add_parser("backfill")
    fill.add_argument("--kind", choices=sorted({v[0] for v in TEMPLATES.values()}))
    fill.add_argument("--template-version", choices=TEMPLATES)
    fill.add_argument("--after-id", type=UUID)
    for cmd in (fill, commands.add_parser("cleanup")):
        cmd.add_argument("--limit", type=int, default=100)
        mode = cmd.add_mutually_exclusive_group()
        mode.add_argument("--dry-run", action="store_true")
        mode.add_argument("--apply", action="store_true")
    repeat = commands.add_parser("retry")
    repeat.add_argument("--document-id", required=True, type=UUID)
    repeat.add_argument("--apply", required=True, action="store_true")
    commands.add_parser("stats")
    args = parser.parse_args()
    if getattr(args, "limit", 1) < 1:
        parser.error("Требуется положительный лимит")
    cfg, factory = DocumentSettings(), get_session_factory()
    if args.action == "backfill":
        if args.kind and args.template_version and TEMPLATES[args.template_version][0] != args.kind:
            parser.error("Шаблон не соответствует типу акта")
        counts = backfill(factory, args.limit, args.apply, args.kind,
                          args.template_version, args.after_id)
        print(dict(counts))
        return int(bool(counts["failed"]))
    if args.action == "retry":
        success = retry(factory, args.document_id, cfg)
        print(args.document_id, "QUEUED" if success else "Повтор запрещён")
        return int(not success)
    if args.action == "cleanup":
        print("Кандидаты", cleanup(factory, cfg, args.limit, args.apply))
    else:
        print(stats(factory))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
