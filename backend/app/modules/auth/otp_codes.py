"""Выбор нового OTP без зависимости от модели challenge."""

from collections.abc import Callable


def select_random_code(
    generate: Callable[[], str], matches_previous: Callable[[str], bool],
) -> str:
    """Сохраняет существующее правило случайной генерации при повторной выдаче."""
    code = generate()
    while matches_previous(code):
        code = generate()
    return code
