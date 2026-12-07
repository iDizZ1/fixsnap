from unittest.mock import Mock

from fastapi.testclient import TestClient
from sqlalchemy.exc import OperationalError

from app.db.session import get_db
from app.main import create_app


def test_health_without_database() -> None:
    with TestClient(create_app()) as client:
        response = client.get("/api/v1/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_readiness_with_available_database() -> None:
    app = create_app()
    db = Mock()
    app.dependency_overrides[get_db] = lambda: db
    with TestClient(app) as client:
        response = client.get("/api/v1/ready")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "database": "ok"}
    db.execute.assert_called_once()
    assert str(db.execute.call_args.args[0]) == "SELECT 1"


def test_readiness_with_unavailable_database() -> None:
    app = create_app()
    db = Mock()
    db.execute.side_effect = OperationalError("SELECT 1", {}, Exception("БД недоступна"))
    app.dependency_overrides[get_db] = lambda: db
    with TestClient(app) as client:
        response = client.get("/api/v1/ready")
    assert response.status_code == 503
    assert response.json() == {
        "error": {
            "code": "SERVICE_UNAVAILABLE",
            "message": "База данных недоступна",
            "details": {},
        }
    }
