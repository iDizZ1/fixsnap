import pytest
from fastapi.testclient import TestClient

from app.core.exceptions import (
    AppError,
    BusinessValidationError,
    ConflictError,
    InvalidStateError,
    NotFoundError,
    PermissionDeniedError,
    RateLimitedError,
    RevisionConflictError,
    ServiceUnavailableError,
    UnauthorizedError,
)
from app.main import create_app


@pytest.mark.parametrize(
    ("error", "status_code", "code", "details"),
    [
        (NotFoundError(), 404, "NOT_FOUND", {}),
        (PermissionDeniedError(), 403, "PERMISSION_DENIED", {}),
        (ConflictError(), 409, "CONFLICT", {}),
        (InvalidStateError(), 409, "INVALID_STATE", {}),
        (RevisionConflictError(7), 409, "INVENTORY_REVISION_CONFLICT", {"current_revision": 7}),
        (BusinessValidationError(), 422, "VALIDATION_ERROR", {}),
        (UnauthorizedError(), 401, "UNAUTHORIZED", {}),
        (RateLimitedError(30), 429, "RATE_LIMITED", {}),
        (ServiceUnavailableError(), 503, "SERVICE_UNAVAILABLE", {}),
    ],
)
def test_app_error_format(
    error: AppError, status_code: int, code: str, details: dict[str, object]
) -> None:
    app = create_app()

    @app.get("/test-error")
    def endpoint() -> None:
        raise error

    with TestClient(app) as client:
        response = client.get("/test-error")
    assert response.status_code == status_code
    assert response.json() == {
        "error": {"code": code, "message": error.message, "details": details}
    }
    if status_code == 401:
        assert response.headers["WWW-Authenticate"] == "Bearer"
    if status_code == 429:
        assert response.headers["Retry-After"] == "30"


def test_module_specific_error() -> None:
    class InvalidCodeError(BusinessValidationError):
        code = "INVALID_CODE"
        default_message = "Неверный или недействительный код"

    app = create_app()

    @app.get("/test-error")
    def endpoint() -> None:
        raise InvalidCodeError()

    with TestClient(app) as client:
        response = client.get("/test-error")
    assert response.status_code == 422
    assert response.json() == {
        "error": {
            "code": "INVALID_CODE",
            "message": "Неверный или недействительный код",
            "details": {},
        }
    }
