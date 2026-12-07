from datetime import UTC, datetime
from uuid import uuid4

from sqlalchemy import inspect, select
from sqlalchemy.engine import Engine

from alembic import command
from alembic.config import Config
from app.core.config import BACKEND_DIR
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
        }
        assert connection.scalar(select(User.id).where(User.id == user_id)) == user_id

        command.upgrade(config, "head")
        command.check(config)
        assert connection.scalar(select(User.id).where(User.id == user_id)) == user_id
