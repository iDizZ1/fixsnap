from datetime import UTC, datetime, timedelta, timezone
from uuid import uuid4

import pytest
from pydantic import ValidationError

from app.modules.acts.schemas import PrepareCommand, RevisionCommand, SignCommand
from app.modules.acts.security import canonical_bytes, signature_code_hmac, snapshot_digest


@pytest.mark.parametrize("revision", [0, -1, True, 1.5, "1", 2**63])
def test_prepare_rejects_invalid_revision(revision):
    with pytest.raises(ValidationError):
        PrepareCommand(review_id=uuid4(), expected_revision=revision)


@pytest.mark.parametrize("digest", ["A" * 64, "a" * 63, "g" * 64, "a" * 65, 123])
def test_invalid_digest(digest):
    with pytest.raises(ValidationError):
        RevisionCommand(expected_sha256=digest)


@pytest.mark.parametrize("code", ["12345", "1234567", "１２３４５６", 123456, "12345a"])
def test_invalid_code(code):
    with pytest.raises(ValidationError):
        SignCommand(expected_sha256="a" * 64, challenge_id=uuid4(), code=code, accepted=True)


def test_valid_code_preserves_leading_zero_and_hides_repr():
    command = SignCommand(expected_sha256="a" * 64, challenge_id=uuid4(), code="012345",
                          accepted=True)
    assert command.code == "012345"
    assert "012345" not in repr(command)


@pytest.mark.parametrize("extra", ["user_id", "signed_at", "role", "snapshot", "state"])
def test_no_server_fields(extra):
    with pytest.raises(ValidationError):
        PrepareCommand.model_validate({"review_id": uuid4(), "expected_revision": 1, extra: 1})


def test_canonical_snapshot_is_order_independent_and_utc():
    first = datetime(2026, 12, 12, 10, 0, tzinfo=UTC)
    second = first.astimezone(timezone(timedelta(hours=3)))
    assert canonical_bytes({"b": first, "a": "Кухня"}) == canonical_bytes(
        {"a": "Кухня", "b": second},
    )
    assert snapshot_digest({"a": 1}) != snapshot_digest({"a": 2})


@pytest.mark.parametrize("value", [float("nan"), float("inf"), datetime(2026, 1, 1)])
def test_invalid_snapshot_values(value):
    with pytest.raises(ValueError):
        canonical_bytes({"x": value})


def test_signature_code_bound_to_all_fields():
    args = [b"s" * 32, uuid4(), uuid4(), "a" * 64, uuid4(), "+79161234501", "012345"]
    original = signature_code_hmac(*args)
    replacements = [b"t" * 32, uuid4(), uuid4(), "b" * 64, uuid4(), "+79161234502", "123456"]
    for index, replacement in enumerate(replacements):
        changed = args.copy()
        changed[index] = replacement
        assert signature_code_hmac(*changed) != original


@pytest.mark.parametrize("accepted", [False, 1, "true", None])
def test_signature_requires_explicit_consent(accepted):
    with pytest.raises(ValidationError):
        SignCommand(expected_sha256="a" * 64, challenge_id=uuid4(), code="012345",
                    accepted=accepted)


def test_signature_requires_consent_field():
    with pytest.raises(ValidationError):
        SignCommand(expected_sha256="a" * 64, challenge_id=uuid4(), code="012345")
