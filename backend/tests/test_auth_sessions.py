from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from threading import Barrier

import pytest
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from app.modules.auth.config import AuthSettings
from app.modules.auth.errors import AuthError
from app.modules.auth.models import AuthSession
from app.modules.auth.security import decode_access_token, hash_refresh_token, refresh_session_id
from app.modules.auth.sessions import (
    create_session,
    get_active_session,
    refresh_session,
    revoke_session,
)
from app.modules.users.models import User


def _user(db: Session, phone: str) -> User:
    user = User(phone_e164=phone, phone_verified_at=datetime.now(UTC))
    db.add(user)
    db.flush()
    return user


def test_refresh_and_logout_are_scoped_to_session(db_session, auth_settings) -> None:
    user = _user(db_session, "+12025550121")
    now = datetime.now(UTC)
    first = create_session(db_session, auth_settings, user.id, now=now)
    second = create_session(db_session, auth_settings, user.id, now=now)
    db_session.commit()

    sid = refresh_session_id(first.refresh_token)
    row = db_session.get(AuthSession, sid)
    assert row.refresh_token_hash == hash_refresh_token(first.refresh_token)
    expires_at = row.expires_at

    rotated = refresh_session(db_session, auth_settings, first.refresh_token)
    assert rotated.refresh_token != first.refresh_token
    assert row.expires_at == expires_at
    assert row.refresh_token_hash == hash_refresh_token(rotated.refresh_token)
    assert decode_access_token(auth_settings, first.access_token).session_id == sid
    with pytest.raises(AuthError, match="UNAUTHORIZED"):
        refresh_session(db_session, auth_settings, first.refresh_token)

    revoke_session(db_session, sid, user.id)
    with pytest.raises(AuthError, match="UNAUTHORIZED"):
        get_active_session(db_session, sid, user.id)
    assert refresh_session(db_session, auth_settings, second.refresh_token)


@pytest.mark.parametrize("inactive", [False, True])
def test_refresh_rejects_unavailable_session(db_session, auth_settings, inactive) -> None:
    now = datetime.now(UTC)
    user = _user(db_session, "+12025550122")
    if inactive:
        user.deactivated_at = now
    created = now if inactive else now - timedelta(days=31)
    tokens = create_session(db_session, auth_settings, user.id, now=created)
    db_session.commit()
    with pytest.raises(AuthError, match="UNAUTHORIZED"):
        refresh_session(db_session, auth_settings, tokens.refresh_token)


def test_concurrent_refresh_has_one_winner(
    concurrent_auth_engine: Engine, auth_settings: AuthSettings,
) -> None:
    with Session(concurrent_auth_engine) as db:
        user = _user(db, "+12025550123")
        original = create_session(db, auth_settings, user.id, now=datetime.now(UTC))
        db.commit()

    barrier = Barrier(2)

    def refresh(_: int) -> bool:
        with Session(concurrent_auth_engine) as db:
            barrier.wait(timeout=5)
            try:
                refresh_session(db, auth_settings, original.refresh_token)
            except AuthError as error:
                assert error.code == "UNAUTHORIZED"
                return False
            return True

    with ThreadPoolExecutor(max_workers=2) as pool:
        assert sorted(pool.map(refresh, range(2))) == [False, True]
