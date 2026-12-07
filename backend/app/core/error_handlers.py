from fastapi import FastAPI, Request
from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse

from app.core.exceptions import AppError

def error_response(
    status_code: int,
    code: str,
    message: str,
    *,
    details: dict[str, object] | None = None,
    headers: dict[str, str] | None = None,
) -> JSONResponse:
    """Общий формат ошибок API."""
    response_headers = dict(headers or {})
    if status_code == 401 and not any(
        name.lower() == "www-authenticate" for name in response_headers
    ):
        response_headers["WWW-Authenticate"] = "Bearer"
    return JSONResponse(
        status_code=status_code,
        content=jsonable_encoder({
            "error": {"code": code, "message": message, "details": details or {}}
        }),
        headers=response_headers,
    )


async def handle_app_error(request: Request, exc: AppError) -> JSONResponse:
    return error_response(
        exc.status_code,
        exc.code,
        exc.message,
        details=exc.details,
        headers=exc.headers,
    )


def register_error_handlers(application: FastAPI) -> None:
    """Подключаем обработчики один раз при создании приложения."""
    application.add_exception_handler(AppError, handle_app_error)
