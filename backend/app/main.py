from fastapi import FastAPI

from app.api.router import api_router
from app.core.error_handlers import register_error_handlers


def create_app() -> FastAPI:
    application = FastAPI(title="FixSnap API", version="0.1.0")
    register_error_handlers(application)
    application.include_router(api_router, prefix="/api/v1")
    return application


app = create_app()
