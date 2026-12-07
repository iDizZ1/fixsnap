from fastapi import FastAPI, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException

from app.core.exceptions import AppError

_HTTP_ERRORS: dict[int, tuple[str, str]] = {
    400: ("BAD_REQUEST", "Некорректный запрос"),
    401: ("UNAUTHORIZED", "Требуется авторизация"),
    403: ("PERMISSION_DENIED", "Недостаточно прав для выполнения действия"),
    404: ("NOT_FOUND", "Объект не найден"),
    405: ("METHOD_NOT_ALLOWED", "Метод запроса не поддерживается"),
    409: ("CONFLICT", "Конфликт данных"),
    422: ("VALIDATION_ERROR", "Некорректные данные"),
    429: ("RATE_LIMITED", "Слишком много запросов. Повторите попытку позже"),
    500: ("INTERNAL_ERROR", "Внутренняя ошибка сервера"),
    503: ("SERVICE_UNAVAILABLE", "Сервис временно недоступен"),
}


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


async def handle_validation_error(
    request: Request, exc: RequestValidationError
) -> JSONResponse:
    # Pydantic может включать введённый код, токен или другие секреты в ошибку.
    # Не возвращаем исходное тело запроса, input, ctx и текст сторонних ошибок.
    return error_response(422, "VALIDATION_ERROR", "Некорректные данные запроса")


async def handle_http_error(request: Request, exc: HTTPException) -> JSONResponse:
    # Для HTTP-ошибок фреймворка используем безопасный текст, а не произвольный detail.
    code, message = _HTTP_ERRORS.get(exc.status_code, ("HTTP_ERROR", "Ошибка HTTP-запроса"))
    # Сохраняем Allow, WWW-Authenticate, Retry-After и остальные заголовки.
    return error_response(exc.status_code, code, message, headers=exc.headers)


async def handle_unexpected_error(request: Request, exc: Exception) -> JSONResponse:
    # Не раскрываем SQL, traceback и внутренние сообщения исключений клиенту.
    return error_response(500, "INTERNAL_ERROR", "Внутренняя ошибка сервера")


def register_error_handlers(application: FastAPI) -> None:
    """Подключаем обработчики один раз при создании приложения."""
    application.add_exception_handler(AppError, handle_app_error)
    application.add_exception_handler(RequestValidationError, handle_validation_error)
    application.add_exception_handler(HTTPException, handle_http_error)
    application.add_exception_handler(Exception, handle_unexpected_error)
