from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest
from alembic.config import Config
from sqlalchemy import inspect, select
from sqlalchemy.engine import Engine
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from alembic import command
from app.core.config import BACKEND_DIR
from app.modules.auth.models import AuthSession
from app.modules.users.models import User


def test_auth_downgrade_keeps_domain_data(postgres_engine: Engine) -> None:
    with postgres_engine.connect() as connection:
        user_id = uuid4()
        connection.execute(
            User.__table__.insert().values(
                id=user_id, phone_e164="+12025550109", phone_verified_at=datetime.now(UTC),
            ),
        )
        original = set(inspect(connection).get_table_names())
        config = Config(str(BACKEND_DIR / "alembic.ini"))
        config.attributes["connection"] = connection
        command.downgrade(config, "0001_domain")
        assert set(inspect(connection).get_table_names()) == original - {
            "auth_challenges", "auth_sessions", "auth_rate_limits",
            "contract_invitations", "invitation_rate_limits",
        }
        assert connection.scalar(select(User.id).where(User.id == user_id)) == user_id

        command.upgrade(config, "head")
        command.check(config)
        assert connection.scalar(select(User.id).where(User.id == user_id)) == user_id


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
