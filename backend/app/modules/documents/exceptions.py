from app.core.exceptions import AppError, ConflictError, ServiceUnavailableError


class Unsigned(ConflictError):
    code = "ACT_NOT_SIGNED"
    default_message = "Не удалось подтвердить подписанную редакцию акта"


class NotReady(ConflictError):
    code = "DOCUMENT_NOT_READY"
    default_message = "Документ ещё не готов"


class Unavailable(ServiceUnavailableError):
    code = "DOCUMENT_UNAVAILABLE"
    default_message = "Документ временно недоступен"


class InvalidTemplate(AppError):
    status_code = 422
    code = "VALIDATION_ERROR"
    default_message = "Неподдерживаемый шаблон документа"


class GenerationError(Exception):
    """Безопасный код отказа, без данных пользователя."""
