"""Захват, рендер и публикация с проверкой владения на каждой границе."""

import logging
from contextlib import contextmanager
from functools import partial
from hashlib import file_digest
from multiprocessing import get_context
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event, Thread
from time import monotonic
from uuid import UUID, uuid4

from sqlalchemy.exc import SQLAlchemyError

from app.integrations.storage.exceptions import (
    EmptyFileError,
    FileTooLargeError,
    StorageAccessError,
    StorageObjectAlreadyExistsError,
)
from app.modules.documents import assets, repository
from app.modules.documents.config import DocumentSettings
from app.modules.documents.exceptions import GenerationError, InvalidTemplate, Unsigned
from app.modules.documents.models import ActDocument, DocumentStorageAttempt
from app.modules.documents.rendering import render_pdf
from app.modules.documents.sources import checked_snapshot
from app.modules.documents.storage import verified_copy

logger = logging.getLogger(__name__)


@contextmanager
def heartbeat(factory, claim, cfg):
    stop = Event()

    def beat():
        while not stop.wait(cfg.heartbeat_seconds):
            try:
                repository.renew(factory, claim, cfg)
            except (repository.LostClaim, SQLAlchemyError):
                return

    thread = Thread(target=beat, daemon=True)
    thread.start()
    try:
        yield
    finally:
        stop.set()
        thread.join(timeout=1)


def _child(data, meta, photos, path, cfg, result):
    try:
        pages = render_pdf(data, meta, photos, path, cfg.max_pages)
        result.send(pages)
    except GenerationError as exc:
        result.send(str(exc))
    except Exception:
        result.send("RENDER_ERROR")


def render(data, meta, photos, path, cfg):
    ctx = get_context("spawn")
    reader, writer = ctx.Pipe(duplex=False)
    with reader, writer:
        process = ctx.Process(target=_child, args=(data, meta, photos, path, cfg, writer))
        process.start()
        try:
            process.join(cfg.render_timeout_seconds)
            if process.is_alive():
                raise GenerationError("RENDER_TIMEOUT")
            if process.exitcode or not reader.poll():
                raise GenerationError("RENDER_ERROR")
            pages = reader.recv()
            if isinstance(pages, str):
                raise GenerationError(pages)
            return pages
        finally:
            if process.is_alive():
                process.kill()
                process.join()
            process.close()


def generate(factory, storage, claim, cfg, directory):
    with factory() as db:
        doc = repository.locked(db, claim)
        meta = doc.render_manifest
        data = checked_snapshot(db, doc)
        records = assets.resolve(db, data, UUID(meta["contract_id"]))
    photos = assets.prepare(storage, records, directory, cfg.max_source_bytes)
    path = directory / "act.pdf"
    started = monotonic()
    pages = render(data, meta, photos, path, cfg)
    logger.info("Документ %s, вёрстка %.2f с", claim.id, monotonic() - started)
    size = path.stat().st_size
    if not 0 < size <= cfg.max_pdf_bytes:
        raise GenerationError("PDF_LIMIT")
    with path.open("rb") as file:
        digest = file_digest(file, "sha256").hexdigest()
    aid = uuid4()
    key = f"documents/{claim.id.hex}/{aid.hex}.pdf"
    try:
        with factory.begin() as db:
            repository.locked(db, claim)
            db.add(DocumentStorageAttempt(
                id=aid, document_id=claim.id, origin_claim_token=claim.token,
                storage_key=key, expected_size_bytes=size, expected_sha256=digest,
                page_count=pages, content_type="application/pdf", state="CANDIDATE",
                write_outcome="UNCONFIRMED",
            ))
    except SQLAlchemyError:
        # Подтверждаем результат неоднозначного commit отдельным чтением ниже.
        pass
    with factory() as db:
        repository.locked(db, claim)
        row = repository.candidate(db, claim.id)
        if not row or row.id != aid or row.origin_claim_token != claim.token:
            raise RuntimeError("Резервирование не подтверждено")
    with path.open("rb") as file:
        try:
            result = storage.put(
                key, file, content_type="application/pdf", max_bytes=cfg.max_pdf_bytes,
            )
        except (StorageAccessError, EmptyFileError, FileTooLargeError):
            raise GenerationError("REJECTED") from None
    if (result.key, result.sha256, result.size_bytes, result.content_type) != (
        key, digest, size, "application/pdf",
    ):
        raise GenerationError("KEY_CONFLICT")
    return aid


def handle_failure(factory, claim, cfg, code, permanent=False):
    with factory.begin() as db:
        doc = repository.locked(db, claim)
        attempt = repository.candidate(db, claim.id)
        fail = partial(repository.fail, db, doc, cfg)
        if not attempt:
            return fail(code, permanent=permanent)
        logger.warning("Документ %s, попытка %s, ошибка %s", claim.id, attempt.id, code)
        attempt.last_error_code = code
        if code == "KEY_CONFLICT":
            attempt.state, attempt.write_outcome = "BLOCKED", "KEY_CONFLICT"
            return fail(code, permanent=True)
        if code == "SOURCE_INVALID":
            attempt.state = "BLOCKED"
            return fail(code, permanent=True)
        if code == "REJECTED" and not claim.candidate:
            attempt.state, attempt.write_outcome = "ABANDONED", "REJECTED"
            attempt.next_cleanup_at = repository.clock(db)
            return fail(code)
        attempt.write_outcome = "UNKNOWN"
        return fail("WRITE_UNCONFIRMED", reconcile=True)


def process(factory, storage, claim, cfg):
    try:
        with TemporaryDirectory() as tmp:
            aid = claim.candidate or generate(factory, storage, claim, cfg, Path(tmp))
        with factory() as db:
            repository.locked(db, claim)
            row = repository.candidate(db, claim.id)
            if claim.candidate:
                checked_snapshot(db, db.get(ActDocument, claim.id))
            if not row or row.id != aid:
                raise repository.LostClaim()
            expected = row.storage_key, row.expected_size_bytes, row.expected_sha256
        with verified_copy(storage, *expected, cfg.max_pdf_bytes):
            pass
        try:
            return repository.publish(factory, claim, aid)
        except SQLAlchemyError:
            with factory() as db:
                doc = db.get(ActDocument, claim.id)
                if doc.state == "READY" and doc.final_attempt_id == aid:
                    return "READY"
            raise
    except repository.LostClaim:
        raise
    except StorageObjectAlreadyExistsError:
        return handle_failure(factory, claim, cfg, "KEY_CONFLICT", True)
    except (EmptyFileError, FileTooLargeError):
        return handle_failure(factory, claim, cfg, "INVALID_ASSET_SIZE", True)
    except (Unsigned, InvalidTemplate, KeyError, ValueError, TypeError):
        return handle_failure(factory, claim, cfg, "SOURCE_INVALID", True)
    except GenerationError as exc:
        return handle_failure(factory, claim, cfg, str(exc), True)
    except Exception as exc:
        logger.warning("Сбой задачи %s (%s)", claim.id, type(exc).__name__)
        return handle_failure(factory, claim, cfg, "TEMPORARY_ERROR")


def run_one(factory, storage, cfg=None):
    cfg = cfg or DocumentSettings()
    claim = repository.claim_next(factory, cfg)
    if not isinstance(claim, repository.Claim):
        return claim
    try:
        with heartbeat(factory, claim, cfg):
            result = process(factory, storage, claim, cfg)
            logger.info("Документ %s, состояние %s", claim.id, result)
            return result
    except repository.LostClaim:
        return "LOST"
