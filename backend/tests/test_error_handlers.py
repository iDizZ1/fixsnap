import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from pydantic import BaseModel, Field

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


def test_validation_does_not_expose_input() -> None:
    class Input(BaseModel):
        code: str = Field(pattern=r"^[0-9]{6}$")

    app = create_app()

    @app.post("/test-validation")
    def endpoint(data: Input) -> None:
        pass

    with TestClient(app) as client:
        response = client.post("/test-validation", json={"code": "private-secret"})
        malformed = client.post("/test-validation", content='{"code":"private-secret"')
    for result in (response, malformed):
        assert result.status_code == 422
        assert result.json() == {
            "error": {
                "code": "VALIDATION_ERROR",
                "message": "Некорректные данные запроса",
                "details": {},
            }
        }
        assert "private-secret" not in result.text


def test_framework_errors() -> None:
    with TestClient(create_app()) as client:
        missing = client.get("/unknown")
        method = client.post("/api/v1/health")
    assert missing.status_code == 404
    assert missing.json()["error"]["code"] == "NOT_FOUND"
    assert method.status_code == 405
    assert method.json()["error"]["code"] == "METHOD_NOT_ALLOWED"
    assert "GET" in method.headers["Allow"]


def test_http_exception_preserves_headers_without_exposing_detail() -> None:
    app = create_app()

    @app.get("/test-error")
    def endpoint() -> None:
        raise HTTPException(
            status_code=429, detail="private-secret", headers={"Retry-After": "45"}
        )

    with TestClient(app) as client:
        response = client.get("/test-error")
    assert response.status_code == 429
    assert response.json()["error"]["code"] == "RATE_LIMITED"
    assert response.headers["Retry-After"] == "45"
    assert "private-secret" not in response.text


def test_unexpected_error_is_safe() -> None:
    app = create_app()

    @app.get("/test-error")
    def endpoint() -> None:
        raise RuntimeError("private-secret")

    # Starlette повторно выбрасывает серверную ошибку после отправки ответа.
    with TestClient(app, raise_server_exceptions=False) as client:
        response = client.get("/test-error")
    assert response.status_code == 500
    assert response.json() == {
        "error": {
            "code": "INTERNAL_ERROR",
            "message": "Внутренняя ошибка сервера",
            "details": {},
        }
    }
    assert "private-secret" not in response.text
