from collections.abc import Awaitable, Callable

from fastapi import Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.routing import APIRoute
from sqlalchemy.exc import InterfaceError, OperationalError, TimeoutError

from app.modules.auth.errors import AuthError, AuthErrorCode

_ERRORS: dict[AuthErrorCode, tuple[int, str]] = {
    "UNAUTHORIZED": (401, "Требуется действующий токен"),
    "ACCOUNT_INACTIVE": (403, "Аккаунт деактивирован"),
    "VALIDATION_ERROR": (422, "Некорректные данные запроса"),
    "INVALID_CODE": (422, "Неверный или недействительный код"),
    "INVALID_STATE": (409, "Этот запрос кода нельзя переиздать"),
    "RATE_LIMITED": (429, "Слишком много запросов"),
    "SERVICE_UNAVAILABLE": (503, "Сервис временно недоступен"),
}


def _error_response(error: AuthError) -> JSONResponse:
    status, message = _ERRORS[error.code]
    headers = {"Cache-Control": "no-store"}
    if status == 401:
        headers["WWW-Authenticate"] = "Bearer"
    if error.retry_after is not None:
        headers["Retry-After"] = str(error.retry_after)
    return JSONResponse(
        status_code=status,
        content={"error": {"code": error.code, "message": message, "details": {}}},
        headers=headers,
    )


class AuthRoute(APIRoute):
    def get_route_handler(self) -> Callable[[Request], Awaitable[Response]]:
        handle_request = super().get_route_handler()

        async def handle(request: Request) -> Response:
            try:
                response = await handle_request(request)
            except AuthError as error:
                return _error_response(error)
            except RequestValidationError:
                return _error_response(AuthError("VALIDATION_ERROR"))
            except (OperationalError, InterfaceError, TimeoutError):
                return _error_response(AuthError("SERVICE_UNAVAILABLE"))
            response.headers["Cache-Control"] = "no-store"
            return response

        return handle
