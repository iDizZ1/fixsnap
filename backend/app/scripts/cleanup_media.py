"""Очистка фотографий по долговременному журналу."""

import argparse
import logging

from sqlalchemy.exc import SQLAlchemyError

from app.core.exceptions import AppError
from app.db import models  # noqa: F401 - регистрация моделей
from app.db.session import get_session_factory
from app.integrations.storage.dependencies import get_storage_provider
from app.integrations.storage.exceptions import StorageError
from app.modules.media.cleanup import candidates, run_batch
from app.modules.media.config import get_media_settings

logger = logging.getLogger(__name__)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--dry-run", action="store_true", help="Показать подходящие попытки")
    mode.add_argument("--apply", action="store_true", help="Разрешить обработку и удаление")
    parser.add_argument("--limit", type=int, default=50, help="Предел попыток за один запуск")
    args = parser.parse_args()
    if not 1 <= args.limit <= 1000:
        parser.error("Укажите размер пачки от 1 до 1000")
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    try:
        factory = get_session_factory()
        if args.apply:
            results = run_batch(factory, get_storage_provider(), get_media_settings(), args.limit)
            for result, count in results.items():
                logger.info("Очистка Media %s: %s", result.name, count)
        else:
            for entry_id in candidates(factory, args.limit):
                logger.info("Подходит для очистки: %s", entry_id)
    except (AppError, StorageError, SQLAlchemyError, ValueError) as error:
        logger.error("Очистка Media недоступна: %s", type(error).__name__)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
