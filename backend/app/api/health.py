import logging
from typing import Annotated

from alembic.util.exc import CommandError
from fastapi import APIRouter, Depends, Request
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.exceptions import ServiceUnavailableError
from app.db.schema import expected_head
from app.db.session import get_db

logger = logging.getLogger(__name__)
router = APIRouter(tags=["health"])


@router.get("/health")
def health() -> dict[str, str]:
    """Проверка работы API независимо от состояния базы данных."""
    return {"status": "ok"}


@router.get("/ready")
def ready(request: Request, db: Annotated[Session, Depends(get_db)]) -> dict[str, str]:
    """Проверка БД и, на стенде, версии схемы той же сборки."""
    try:
        db.execute(text("SELECT 1"))
    except SQLAlchemyError:
        logger.warning("Не удалось проверить доступность базы данных")
        raise ServiceUnavailableError("База данных недоступна") from None
    deployment = request.app.state.deployment
    if deployment.enabled:
        try:
            if list(db.scalars(text("SELECT version_num FROM alembic_version"))) != [
                expected_head(deployment.alembic_config),
            ]:
                raise RuntimeError("Версия схемы отличается")
        except (SQLAlchemyError, RuntimeError, CommandError, OSError):
            logger.warning("Схема базы данных не готова")
            raise ServiceUnavailableError("Схема базы данных не готова") from None
    return {"status": "ok", "database": "ok"}
