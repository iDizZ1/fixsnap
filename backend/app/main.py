import asyncio
import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager, suppress

from fastapi import FastAPI
from pydantic import ValidationError

from app.api.router import api_router
from app.core.error_handlers import register_error_handlers
from app.db import models  # noqa: F401 - регистрация связей ORM
from app.integrations.otp.mailbox import TestMailboxProvider
from app.modules.auth.config import AuthEnvironment, AuthSettings
from app.modules.media.http import MediaResponseMiddleware

logger = logging.getLogger(__name__)


async def expire_test_messages(mailbox: TestMailboxProvider) -> None:
    while True:
        await asyncio.sleep(15)
        try:
            await asyncio.to_thread(mailbox.expire)
        except (OSError, ValueError, TypeError):
            logger.warning("Не удалось очистить тестовую доставку")


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    cleanup = None
    try:
        environment = AuthEnvironment()
        if environment.env == "production" or environment.otp_provider == "test_mailbox":
            settings = AuthSettings()
            if settings.otp_provider == "test_mailbox":
                assert settings.test_mailbox_root is not None
                mailbox = TestMailboxProvider(
                    settings.test_mailbox_root, settings.test_mailbox_aliases,
                )
                mailbox.check_directory()
                cleanup = asyncio.create_task(expire_test_messages(mailbox))
    except (ValidationError, OSError):
        raise RuntimeError("Некорректная конфигурация авторизации") from None
    try:
        yield
    finally:
        if cleanup is not None:
            cleanup.cancel()
            with suppress(asyncio.CancelledError):
                await cleanup


def create_app() -> FastAPI:
    application = FastAPI(title="FixSnap API", version="0.1.0", lifespan=lifespan)
    register_error_handlers(application)
    application.add_middleware(MediaResponseMiddleware)
    application.include_router(api_router, prefix="/api/v1")
    return application


app = create_app()