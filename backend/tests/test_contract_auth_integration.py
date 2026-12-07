from typing import Annotated

import pytest
from fastapi import APIRouter, FastAPI
from fastapi.testclient import TestClient
from sqlalchemy.exc import InterfaceError, OperationalError, TimeoutError

from app.core.error_handlers import register_error_handlers
from app.modules.auth.errors import AuthError


@pytest.mark.parametrize(
    ("code", "status"),
    [
        ("UNAUTHORIZED", 401),
        ("ACCOUNT_INACTIVE", 403),
        ("INVALID_STATE", 409),
        ("VALIDATION_ERROR", 422),
        ("INVALID_CODE", 422),
        ("RATE_LIMITED", 429),
        ("SERVICE_UNAVAILABLE", 503),
    ],
)
def test_auth_errors_on_normal_router(code, status) -> None:
    app = FastAPI()
    register_error_handlers(app)
    router = APIRouter()

    @router.get("/test-protected")
    def endpoint() -> None:
        raise AuthError(code, retry_after=20 if status == 429 else None)

    app.include_router(router)
    with TestClient(app) as client:
        response = client.get("/test-protected")
    assert response.status_code == status
    error = response.json()["error"]
    assert error["code"] == code and error["message"] and error["details"] == {}
    assert response.headers["Cache-Control"] == "no-store"
    if status == 401:
        assert response.headers["WWW-Authenticate"] == "Bearer"
    if status == 429:
        assert response.headers["Retry-After"] == "20"


@pytest.mark.parametrize(
    "error",
    [
        InterfaceError("SELECT private-secret", {}, RuntimeError("private-secret")),
        OperationalError("SELECT private-secret", {}, RuntimeError("private-secret")),
        TimeoutError("private-secret"),
    ],
)
def test_db_unavailable_on_normal_router(error) -> None:
    app = FastAPI()
    register_error_handlers(app)

    @app.get("/test-protected")
    def endpoint() -> None:
        raise error

    with TestClient(app) as client:
        response = client.get("/test-protected")
    assert response.status_code == 503
    assert response.json()["error"]["code"] == "SERVICE_UNAVAILABLE"
    assert response.headers["Cache-Control"] == "no-store"
    assert "private-secret" not in response.text


def test_real_auth_dependency_on_normal_router(monkeypatch) -> None:
    from fastapi import Depends

    from app.main import create_app
    from app.modules.auth.config import get_auth_settings
    from app.modules.auth.dependencies import get_current_user
    from app.modules.users.models import User

    app = create_app()
    router = APIRouter()

    @router.get("/test-protected")
    def endpoint(actor: Annotated[User, Depends(get_current_user)]) -> dict[str, str]:
        return {"id": str(actor.id)}

    app.include_router(router)
    monkeypatch.setenv("AUTH_ENV", "disabled")
    get_auth_settings.cache_clear()
    try:
        with TestClient(app) as client:
            response = client.get("/test-protected")
            unavailable = client.get("/test-protected", headers={"Authorization": "Bearer invalid"})
    finally:
        get_auth_settings.cache_clear()
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "UNAUTHORIZED"
    assert response.headers["WWW-Authenticate"] == "Bearer"
    assert unavailable.status_code == 503
    assert unavailable.json()["error"]["code"] == "SERVICE_UNAVAILABLE"
