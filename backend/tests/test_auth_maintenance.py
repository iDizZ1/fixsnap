from datetime import UTC, datetime, timedelta

from app.modules.auth.maintenance import CleanupCounts, cleanup_expired_auth_data
from app.modules.auth.models import AuthChallenge, AuthRateLimit, AuthSession
from app.modules.users.models import User


def test_cleanup_respects_retention_and_cooldown(db_session, auth_settings) -> None:
    now = datetime.now(UTC)
    old, recent = now - timedelta(days=40), now - timedelta(days=2)
    user = User(phone_e164="+12025550151", phone_verified_at=old)
    db_session.add(user)
    db_session.flush()

    removed_challenge = AuthChallenge(
        phone_e164="+12025550151", provider="fake", code_hmac=b"x" * 32,
        created_at=old, expires_at=old + timedelta(minutes=5), max_attempts=5,
    )
    cooling_challenge = AuthChallenge(
        phone_e164="+12025550152", provider="fake", code_hmac=b"x" * 32,
        created_at=recent, expires_at=recent + timedelta(minutes=5), max_attempts=5,
    )
    retained_challenge = AuthChallenge(
        phone_e164="+12025550153", provider="fake", code_hmac=b"x" * 32,
        created_at=now, expires_at=now + timedelta(minutes=5), max_attempts=5,
    )
    removed_session = AuthSession(
        user_id=user.id, refresh_token_hash=b"x" * 32,
        created_at=old, last_used_at=old, expires_at=old + timedelta(days=1),
    )
    retained_session = AuthSession(
        user_id=user.id, refresh_token_hash=b"y" * 32,
        created_at=recent, last_used_at=recent, expires_at=now + timedelta(days=1),
    )
    removed_window = AuthRateLimit(
        scope="SEND_IP", subject_hmac=b"x" * 32,
        window_start=old, window_end=old + timedelta(hours=1),
    )
    retained_window = AuthRateLimit(
        scope="SEND_IP", subject_hmac=b"x" * 32,
        window_start=now, window_end=now + timedelta(hours=1),
    )
    removed = [removed_challenge, removed_session, removed_window]
    kept = [cooling_challenge, retained_challenge, retained_session, retained_window]
    db_session.add_all(removed + kept)
    db_session.flush()
    deleted_keys = [(type(row), row.id) for row in removed]
    kept_keys = [(type(row), row.id) for row in kept]

    settings = auth_settings.model_copy(
        update={"otp_resend_seconds": 3 * 86400, "challenge_retention_days": 1},
    )
    assert cleanup_expired_auth_data(db_session, settings, now=now) == CleanupCounts(1, 1, 1)
    db_session.expunge_all()
    for model, pk in deleted_keys:
        assert db_session.get(model, pk) is None
    for model, pk in kept_keys:
        assert db_session.get(model, pk) is not None
    assert cleanup_expired_auth_data(db_session, settings, now=now) == CleanupCounts(0, 0, 0)
