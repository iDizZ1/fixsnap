"""Обработка очереди локальной имитации доставки."""

import argparse
import logging
import signal
from collections import Counter
from threading import Event

from sqlalchemy.exc import SQLAlchemyError

from app.db.session import get_session_factory
from app.modules.notifications.config import stub_enabled
from app.modules.notifications.worker import run_one


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--once", action="store_true")
    mode.add_argument("--poll", action="store_true")
    parser.add_argument("--stub", action="store_true", required=True)
    parser.add_argument("--limit", type=int, default=20, choices=range(1, 101), metavar="1..100")
    args = parser.parse_args()
    if not stub_enabled():
        parser.error(
            "Для stub нужны NOTIFICATIONS_STUB_ENABLED=true и AUTH_ENV=development или test",
        )

    logging.basicConfig(level=logging.INFO)
    logger, stopped, factory = logging.getLogger(__name__), Event(), get_session_factory()

    def stop(_signum, _frame):
        stopped.set()

    signal.signal(signal.SIGINT, stop)
    signal.signal(signal.SIGTERM, stop)
    failed = False
    while not stopped.is_set():
        counts = Counter()
        try:
            for _ in range(args.limit):
                if stopped.is_set():
                    break
                result = run_one(factory)
                if result is None:
                    break
                counts[result] += 1
        except SQLAlchemyError:
            logger.warning("Ошибка доступа к очереди уведомлений")
            failed = True
        if counts:
            logger.info("Состояния доставки: %s", dict(counts))
        if args.once:
            return int(failed or bool(counts["FAILED"]))
        if failed or sum(counts.values()) < args.limit:
            stopped.wait(2)
        failed = False
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
