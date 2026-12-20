"""Выбор нового OTP без зависимости от модели challenge."""

from collections.abc import Callable
from typing import Literal

from app.modules.auth.config import AuthSettings
from app.modules.auth.errors import AuthError


def select_random_code(
    generate: Callable[[], str], matches_previous: Callable[[str], bool],
) -> str:
    """Сохраняет существующее правило случайной генерации при повторной выдаче."""
    code = generate()
    while matches_previous(code):
        code = generate()
    return code


def select_demo_code(
    candidates: tuple[str, ...], matches_previous: Callable[[str], bool],
) -> str:
    """Не более двух HMAC-проверок; ошибочная конфигурация не запускает цикл."""
    if len(candidates) != 2 or candidates[0] == candidates[1]:
        raise AuthError("SERVICE_UNAVAILABLE")
    for code in candidates:
        if not matches_previous(code):
            return code
    raise AuthError("SERVICE_UNAVAILABLE")


def select_otp_code(
    settings: AuthSettings, purpose: Literal["login", "signature"],
    generate: Callable[[], str], matches_previous: Callable[[str], bool],
) -> str:
    if settings.otp_provider == "demo":
        return select_demo_code(settings.demo_code_pair(purpose), matches_previous)
    if settings.otp_provider == "fake":
        return select_random_code(generate, matches_previous)
    raise AuthError("SERVICE_UNAVAILABLE")


def validate_demo_recipient(settings: AuthSettings, phone: str) -> None:
    if settings.otp_provider == "demo" and not settings.allows_demo_recipient(phone):
        raise AuthError("VALIDATION_ERROR")
