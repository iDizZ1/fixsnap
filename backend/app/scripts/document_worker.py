"""Обработчик очереди PDF."""

import argparse
import logging
import time
from collections import Counter

from sqlalchemy.exc import SQLAlchemyError

from app.db.session import get_session_factory
from app.integrations.storage.dependencies import get_storage_provider
from app.modules.documents.config import DocumentSettings
from app.modules.documents.worker import run_one


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--once", action="store_true")
    mode.add_argument("--poll", action="store_true")
    parser.add_argument("--limit", type=int, default=10)
    args = parser.parse_args()
    if args.limit < 1:
        parser.error("Требуется положительный лимит")
    logging.basicConfig(level=logging.INFO)
    cfg, factory, storage = DocumentSettings(), get_session_factory(), get_storage_provider()
    counts = Counter()
    while args.poll or counts["scanned"] < args.limit:
        try:
            result = run_one(factory, storage, cfg)
        except SQLAlchemyError:
            print("Ошибка доступа к очереди", flush=True)
            if args.once:
                return 1
            result = None
        if not result:
            if args.once:
                break
            time.sleep(cfg.poll_interval_seconds)
            continue
        counts["scanned"] += 1
        counts[result.lower()] += 1
        print(dict(counts), flush=True)
    print(dict(counts))
    return int(bool(counts["failed"]))


if __name__ == "__main__":
    raise SystemExit(main())
