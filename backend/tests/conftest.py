import os
from collections.abc import Iterator
from contextlib import contextmanager
from uuid import uuid4

import pytest
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.engine import Engine, make_url
from sqlalchemy.exc import ArgumentError
from sqlalchemy.orm import Session
from sqlalchemy.pool import NullPool
from sqlalchemy.schema import CreateSchema, DropSchema

from alembic import command
from app.core.config import BACKEND_DIR
from app.db import models  # noqa: F401 - регистрация моделей
from app.db.base import Base
from app.db.session import get_db
from app.integrations.otp.fake import FakeOtpProvider
from app.main import create_app
from app.modules.auth.config import AuthSettings
from app.modules.auth.dependencies import get_configured_auth_settings
from app.modules.auth.router import get_otp_provider


def pytest_addoption(parser: pytest.Parser) -> None:
    parser.addoption(
        "--require-postgres",
        action="store_true",
        help="Требовать TEST_DATABASE_URL вместо пропуска тестов PostgreSQL",
    )


def pytest_configure(config: pytest.Config) -> None:
    if config.getoption("--require-postgres") and not os.getenv("TEST_DATABASE_URL"):
        raise pytest.UsageError("Для --require-postgres необходимо указать TEST_DATABASE_URL")


def pytest_collection_modifyitems(items: list[pytest.Item]) -> None:
    # Учитываем и транзитивные зависимости фикстур, например auth_client -> db_session.
    for item in items:
        if isinstance(item, pytest.Function) and {
            "postgres_engine", "concurrent_auth_engine",
        }.intersection(item.fixturenames):
            item.add_marker(pytest.mark.postgres)


@pytest.fixture
def auth_settings() -> AuthSettings:
    return AuthSettings(
        env="test",
        allow_fake_otp_in_production=False,
        otp_provider="fake",
        jwt_secret="j" * 32,
        otp_hmac_secret="o" * 32,
        rate_limit_secret="r" * 32,
        _env_file=None,
    )


@pytest.fixture
def demo_settings(auth_settings: AuthSettings) -> AuthSettings:
    # Fictional NANP 555-01xx numbers; these codes exist only in test fixtures.
    return AuthSettings(
        **(auth_settings.model_dump() | {
            "otp_provider": "demo", "demo_enabled": True,
            "demo_owner_phone": "+1 (202) 555-0101",
            "demo_tenant_phone": "+12025550102",
            "demo_login_codes": "012301,012302",
            "demo_signature_codes": "023401,023402",
        }),
        _env_file=None,
    )


@pytest.fixture(scope="session")
def postgres_engine() -> Iterator[Engine]:
    with _isolated_postgres_engine() as engine:
        yield engine


@pytest.fixture
def concurrent_auth_engine() -> Iterator[Engine]:
    """Изолирует тесты, которые фиксируют данные через несколько соединений."""
    with _isolated_postgres_engine() as engine:
        yield engine


@contextmanager
def _isolated_postgres_engine() -> Iterator[Engine]:
    """Поднимаем схему тестов в отдельной БД, не меняя базу разработки."""
    raw_url = os.getenv("TEST_DATABASE_URL")
    if not raw_url:
        pytest.skip("Укажите TEST_DATABASE_URL для тестов PostgreSQL")
    try:
        url = make_url(raw_url)
    except ArgumentError:
        pytest.fail("Некорректный TEST_DATABASE_URL", pytrace=False)
    if url.drivername != "postgresql+psycopg" or url.database != "fixsnap_test":
        pytest.fail("Для тестов нужна отдельная БД fixsnap_test и psycopg", pytrace=False)

    schema = f"fixsnap_test_{uuid4().hex}"
    admin = create_engine(url, poolclass=NullPool, connect_args={"connect_timeout": 5})
    engine = None
    created = False
    try:
        with admin.begin() as connection:
            if connection.scalar(text("SELECT current_database()")) != "fixsnap_test":
                pytest.fail("Подключение ведёт не к тестовой БД", pytrace=False)
            connection.execute(CreateSchema(schema))
        created = True
        engine = create_engine(
            url,
            poolclass=NullPool,
            connect_args={"connect_timeout": 5, "options": f"-csearch_path={schema}"},
        )
        # Проверяем настоящую миграцию в обе стороны, затем снова создаём таблицы.
        with engine.begin() as connection:
            assert connection.scalar(text("SELECT current_schema()")) == schema
            config = Config(str(BACKEND_DIR / "alembic.ini"))
            config.attributes["connection"] = connection
            command.upgrade(config, "head")
            assert set(inspect(connection).get_table_names()) == (
                set(Base.metadata.tables) | {"alembic_version"}
            )
            command.check(config)
            command.downgrade(config, "base")
            assert set(inspect(connection).get_table_names()) <= {"alembic_version"}
            command.upgrade(config, "head")
        yield engine
    finally:
        if engine is not None:
            engine.dispose()
        try:
            if created:
                with admin.begin() as connection:
                    connection.execute(DropSchema(schema, cascade=True))
        finally:
            admin.dispose()


@pytest.fixture
def db_session(postgres_engine: Engine) -> Iterator[Session]:
    """Откатываем данные после каждого теста, даже если он завершился ошибкой."""
    with postgres_engine.connect() as connection:
        transaction = connection.begin()
        try:
            with Session(bind=connection, join_transaction_mode="create_savepoint") as session:
                yield session
        finally:
            if transaction.is_active:
                transaction.rollback()


@pytest.fixture
def auth_client(db_session, auth_settings):
    app = create_app()
    fake = FakeOtpProvider()
    app.dependency_overrides[get_db] = lambda: db_session
    app.dependency_overrides[get_configured_auth_settings] = lambda: auth_settings
    app.dependency_overrides[get_otp_provider] = lambda: fake
    with TestClient(app) as client:
        yield client, fake


@pytest.fixture
def demo_client(db_session, demo_settings):
    app = create_app()
    app.dependency_overrides[get_db] = lambda: db_session
    app.dependency_overrides[get_configured_auth_settings] = lambda: demo_settings
    # Не подменяем get_otp_provider: проверяется реальная фабрика и адаптер.
    with TestClient(app) as client:
        yield client


@pytest.fixture
def before_documents(monkeypatch):
    """Воспроизводим подписание до появления очереди в исторических тестах отката."""
    from app.modules.documents import sources

    monkeypatch.setattr(sources, "enqueue_signed_act", lambda db, revision_id: None)
