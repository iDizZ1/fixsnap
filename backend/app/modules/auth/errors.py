from typing import Literal

AuthErrorCode = Literal[
    "UNAUTHORIZED",
    "ACCOUNT_INACTIVE",
    "VALIDATION_ERROR",
    "INVALID_CODE",
    "INVALID_STATE",
    "RATE_LIMITED",
    "SERVICE_UNAVAILABLE",
]


class AuthError(Exception):
    def __init__(self, code: AuthErrorCode, *, retry_after: int | None = None) -> None:
        super().__init__(code)
        self.code = code
        self.retry_after = retry_after
