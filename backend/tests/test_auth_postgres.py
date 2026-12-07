from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest
from alembic.config import Config
from sqlalchemy import MetaData, Table, inspect, select
from sqlalchemy.engine import Engine
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from alembic import command
from app.core.config import BACKEND_DIR
from app.modules.auth.models import AuthSession
from app.modules.users.models import User


def test_auth_downgrade_keeps_domain_data(concurrent_auth_engine: Engine) -> None:
    with concurrent_auth_engine.connect() as connection:
        # Все изменения исторической схемы откатываются при закрытии соединения.
        connection.begin()
        config = Config(str(BACKEND_DIR / "alembic.ini"))
        config.attributes["connection"] = connection
        command.downgrade(config, "0002_auth")

        users = Table("users", MetaData(), autoload_with=connection)
        user_id = uuid4()
        connection.execute(users.insert().values(
            id=user_id, phone_e164="+12025550109", phone_verified_at=datetime.now(UTC),
        ))
        user_query = select(users).where(users.c.id == user_id)
        original_user = connection.execute(user_query).one()
        original = set(inspect(connection).get_table_names())
        command.downgrade(config, "0001_domain")
        assert set(inspect(connection).get_table_names()) == original - {
            "auth_challenges", "auth_sessions", "auth_rate_limits",
        }
        assert connection.execute(user_query).one() == original_user

        command.upgrade(config, "0002_auth")
        assert set(inspect(connection).get_table_names()) == original
        assert connection.execute(user_query).one() == original_user


@pytest.mark.parametrize(
    ("invalid", "constraint"),
    [
        ("foreign_key", "fk_auth_sessions_user_id_users"),
        ("duplicate_hash", "uq_auth_sessions_refresh_token_hash"),
        ("short_hash", "ck_auth_sessions_refresh_hash_length"),
    ],
)
def test_session_constraints(db_session: Session, invalid: str, constraint: str) -> None:
    now = datetime.now(UTC)
    user = User(phone_e164="+12025550154", phone_verified_at=now)
    db_session.add(user)
    db_session.flush()
    dates = {
        "created_at": now,
        "expires_at": now + timedelta(days=1),
        "last_used_at": now,
    }
    db_session.add(AuthSession(user_id=user.id, refresh_token_hash=b"a" * 32, **dates))
    db_session.flush()
    user_id = uuid4() if invalid == "foreign_key" else user.id
    digest = {"duplicate_hash": b"a" * 32, "short_hash": b"a"}.get(invalid, b"b" * 32)

    with pytest.raises(IntegrityError) as rejected, db_session.begin_nested():
        db_session.add(AuthSession(user_id=user_id, refresh_token_hash=digest, **dates))
        db_session.flush()
    assert rejected.value.orig.diag.constraint_name == constraint
