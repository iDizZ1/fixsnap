from typing import ClassVar


class AppError(Exception):
    """Ожидаемая ошибка приложения, которую можно вернуть клиенту."""

    status_code: ClassVar[int] = 500
    code: ClassVar[str] = "INTERNAL_ERROR"
    default_message: ClassVar[str] = "Внутренняя ошибка сервера"

    def __init__(
        self,
        message: str | None = None,
        *,
        details: dict[str, object] | None = None,
        headers: dict[str, str] | None = None,
    ) -> None:
        self.message = self.default_message if message is None else message
        # Сюда передаём только безопасные данные, предназначенные для клиента.
        self.details = dict(details or {})
        self.headers = dict(headers or {})
        super().__init__(self.message)


class NotFoundError(AppError):
    status_code = 404
    code = "NOT_FOUND"
    default_message = "Объект не найден"


class PermissionDeniedError(AppError):
    status_code = 403
    code = "PERMISSION_DENIED"
    default_message = "Недостаточно прав для выполнения действия"


class ConflictError(AppError):
    status_code = 409
    code = "CONFLICT"
    default_message = "Конфликт данных"


class InvalidStateError(ConflictError):
    code = "INVALID_STATE"
    default_message = "Действие недоступно в текущем состоянии"


class RevisionConflictError(ConflictError):
    code = "INVENTORY_REVISION_CONFLICT"
    default_message = "Опись уже изменилась. Обновите данные и повторите действие"

    def __init__(self, current_revision: int) -> None:
        super().__init__(details={"current_revision": current_revision})


class BusinessValidationError(AppError):
    status_code = 422
    code = "VALIDATION_ERROR"
    default_message = "Некорректные данные"


class UnauthorizedError(AppError):
    status_code = 401
    code = "UNAUTHORIZED"
    default_message = "Требуется авторизация"


class RateLimitedError(AppError):
    status_code = 429
    code = "RATE_LIMITED"
    default_message = "Слишком много запросов. Повторите попытку позже"

    def __init__(self, retry_after: int) -> None:
        super().__init__(headers={"Retry-After": str(max(1, retry_after))})


class ServiceUnavailableError(AppError):
    status_code = 503
    code = "SERVICE_UNAVAILABLE"
    default_message = "Сервис временно недоступен"
