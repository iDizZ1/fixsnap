from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from pydantic import ValidationError
from starlette.middleware.trustedhost import TrustedHostMiddleware

from app.api.router import api_router
from app.core.deployment import DeploymentSettings, validate_deployment
from app.core.error_handlers import register_error_handlers
from app.db import models  # noqa: F401 - регистрация связей ORM
from app.modules.auth.config import AuthEnvironment, AuthSettings
from app.modules.media.http import MediaResponseMiddleware


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    try:
        auth = AuthEnvironment()
        if auth.env == "production" or auth.otp_provider == "demo" or auth.demo_enabled:
            AuthSettings()
    except ValidationError:
        raise RuntimeError("Некорректная конфигурация авторизации") from None
    validate_deployment(app.state.deployment)
    yield


def create_app() -> FastAPI:
    application = FastAPI(title="FixSnap API", version="0.1.0", lifespan=lifespan)
    deployment = DeploymentSettings()
    application.state.deployment = deployment
    if deployment.enabled:
        application.add_middleware(TrustedHostMiddleware, allowed_hosts=[deployment.host])
    register_error_handlers(application)
    application.add_middleware(MediaResponseMiddleware)
    application.include_router(api_router, prefix="/api/v1")
    return application


app = create_app()