from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from threading import Barrier
from uuid import uuid4

import pytest
from alembic.config import Config
from sqlalchemy import MetaData, Table, inspect, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from alembic import command
from app.core.config import BACKEND_DIR
from app.core.exceptions import AppError, RateLimitedError
from app.modules.contracts.enums import ContractRole, ContractStatus
from app.modules.contracts.models import Contract, ContractParticipant
from app.modules.invitations import service
from app.modules.invitations.enums import InvitationRateScope
from app.modules.invitations.models import ContractInvitation, InvitationRateLimit
from app.modules.invitations.rate_limits import consume_rate_limits, purge_rate_limits
from app.modules.invitations.schemas import InvitationCredentials
from app.modules.users.models import User
from tests.invitations.helpers import IP, OWNER_PHONE, RECIPIENT_PHONE, WINDOW_START, seed


@pytest.mark.parametrize(
    ("invalid", "constraint"),
    [
        ("pending", "uq_contract_invitations_pending_contract"),
        ("token", "uq_contract_invitations_token_hash"),
        ("code", "uq_contract_invitations_recipient_phone_e164_code_hmac"),
        ("phone", "ck_contract_invitations_phone_format"),
        ("token_length", "ck_contract_invitations_token_hash_length"),
        ("code_length", "ck_contract_invitations_code_hmac_length"),
        ("expiry", "ck_contract_invitations_expiry_order"),
        ("accepted", "ck_contract_invitations_acceptance_fields"),
        ("revoked", "ck_contract_invitations_revocation_field"),
        ("foreign_key", "fk_contract_invitations_contract_id_contracts"),
    ],
)
def test_invitation_constraints(db_session, invalid, constraint):
    owner, recipient, _, contract, another = seed(db_session)
    original = {
        "contract_id": contract.id,
        "created_by_user_id": owner.id,
        "recipient_phone_e164": recipient.phone_e164,
        "token_hash": b"t" * 32,
        "code_hmac": b"c" * 32,
        "created_at": WINDOW_START,
        "expires_at": WINDOW_START + timedelta(hours=72),
    }
    db_session.execute(ContractInvitation.__table__.insert().values(**original))
    changes = {
        "pending": {"contract_id": contract.id},
        "token": {"token_hash": original["token_hash"]},
        "code": {"code_hmac": original["code_hmac"]},
        "phone": {"recipient_phone_e164": "123"},
        "token_length": {"token_hash": b"short"},
        "code_length": {"code_hmac": b"short"},
        "expiry": {"expires_at": WINDOW_START},
        "accepted": {"status": "ACCEPTED"},
        "revoked": {"status": "REVOKED"},
        "foreign_key": {"contract_id": uuid4()},
    }
    invalid_row = original | {
        "contract_id": another.id, "token_hash": b"u" * 32, "code_hmac": b"d" * 32,
    } | changes[invalid]
    with pytest.raises(IntegrityError) as rejected, db_session.begin_nested():
        db_session.execute(ContractInvitation.__table__.insert().values(**invalid_row))
    assert rejected.value.orig.diag.constraint_name == constraint


@pytest.mark.parametrize(
    ("overrides", "constraint"),
    [
        ({"requests_count": -1}, "ck_invitation_rate_limits_nonnegative_count"),
        ({"window_end": WINDOW_START}, "ck_invitation_rate_limits_window_order"),
        ({"subject_hmac": b"short"}, "ck_invitation_rate_limits_subject_hmac_length"),
    ],
)
def test_rate_limit_constraints(db_session, overrides, constraint):
    row = {
        "scope": InvitationRateScope.REDEEM_IP,
        "subject_hmac": b"h" * 32,
        "window_start": WINDOW_START,
        "window_end": WINDOW_START + timedelta(minutes=15),
        "requests_count": 1,
    } | overrides
    with pytest.raises(IntegrityError) as rejected, db_session.begin_nested():
        db_session.execute(InvitationRateLimit.__table__.insert().values(**row))
    assert rejected.value.orig.diag.constraint_name == constraint


def test_invitation_downgrade_preserves_domain_and_auth(concurrent_auth_engine):
    with concurrent_auth_engine.connect() as connection:
        # Закрытие соединения откатывает временный DDL и восстанавливает head.
        connection.begin()
        config = Config(str(BACKEND_DIR / "alembic.ini"))
        config.attributes["connection"] = connection
        command.downgrade(config, "0003_invitations")

        metadata = MetaData()
        users, properties, contracts, participants, sessions = (
            Table(name, metadata, autoload_with=connection)
            for name in (
                "users", "properties", "contracts", "contract_participants", "auth_sessions",
            )
        )
        owner_id, property_id, contract_id = uuid4(), uuid4(), uuid4()
        connection.execute(users.insert().values(
            id=owner_id, phone_e164=OWNER_PHONE, phone_verified_at=WINDOW_START,
        ))
        connection.execute(properties.insert().values(
            id=property_id, manager_user_id=owner_id, city="Москва",
            address_line="Тестовый адрес", timezone="Europe/Moscow",
        ))
        connection.execute(contracts.insert().values(
            id=contract_id, property_id=property_id, created_by_user_id=owner_id,
        ))
        connection.execute(participants.insert().values(
            id=uuid4(), contract_id=contract_id, user_id=owner_id, role="OWNER",
        ))
        connection.execute(sessions.insert().values(
            id=uuid4(), user_id=owner_id, refresh_token_hash=b"s" * 32,
            created_at=WINDOW_START, last_used_at=WINDOW_START,
            expires_at=WINDOW_START + timedelta(days=1),
        ))

        def existing_rows():
            return {
                table.name: connection.execute(select(table).order_by(table.c.id)).all()
                for table in (users, contracts, participants, sessions)
            }

        original_rows = existing_rows()
        original_tables = set(inspect(connection).get_table_names())
        command.downgrade(config, "0002_auth")
        assert set(inspect(connection).get_table_names()) == original_tables - {
            "contract_invitations", "invitation_rate_limits",
        }
        assert existing_rows() == original_rows
        command.upgrade(config, "0003_invitations")
        assert set(inspect(connection).get_table_names()) == original_tables
        assert existing_rows() == original_rows


@pytest.mark.usefixtures("fixed_invitation_clock")
@pytest.mark.parametrize(
    ("left", "right", "outcomes"),
    [
        ("create", "create", [{"issued", "INVITATION_ALREADY_EXISTS"}]),
        ("accept", "accept", [{"accepted", "INVITATION_ALREADY_ACCEPTED"}]),
        ("accept", "revoke", [{"accepted", "INVALID_STATE"}, {"revoked", "INVALID_INVITATION"}]),
        (
            "accept", "resend",
            [{"accepted", "TENANT_ALREADY_EXISTS"}, {"issued", "INVALID_INVITATION"}],
        ),
        ("accept", "cancel", [{"accepted", "has_tenant"}, {"cancelled", "INVALID_STATE"}]),
    ],
)
def test_concurrent_contract_mutations(
    concurrent_auth_engine, invitation_settings, left, right, outcomes,
):
    engine = concurrent_auth_engine
    with Session(engine) as db:
        owner, recipient, _, contract, _ = seed(db)
        owner_id, recipient_id, contract_id = owner.id, recipient.id, contract.id
        db.commit()
        issued = None
        if left != "create":
            issued = service.issue_invitation(
                db, invitation_settings, owner, contract_id, recipient_phone=recipient.phone_e164,
            )
    ready = Barrier(2, timeout=15)

    def perform(action):
        with Session(engine) as db:
            actor = db.get(User, recipient_id if action == "accept" else owner_id)
            ready.wait()
            try:
                if action == "accept":
                    service.accept(
                        db, invitation_settings, actor,
                        InvitationCredentials(token=issued.token), IP,
                    )
                    return "accepted"
                if action == "revoke":
                    service.revoke(db, actor, contract_id, issued.id)
                    return "revoked"
                if action == "cancel":
                    contract = db.get(Contract, contract_id, with_for_update=True)
                    if any(item.role == ContractRole.TENANT for item in contract.participants):
                        return "has_tenant"
                    contract.lifecycle_status = ContractStatus.CANCELLED
                    db.commit()
                    return "cancelled"
                issue_args = (
                    {"previous_id": issued.id} if action == "resend"
                    else {"recipient_phone": RECIPIENT_PHONE}
                )
                service.issue_invitation(db, invitation_settings, actor, contract_id, **issue_args)
                return "issued"
            except AppError as error:
                return error.code

    with ThreadPoolExecutor(max_workers=2) as pool:
        outcome = set(pool.map(perform, [left, right]))
    assert outcome in outcomes
    with Session(engine) as db:
        invitations = list(db.scalars(
            select(ContractInvitation).where(ContractInvitation.contract_id == contract_id),
        ))
        pending = [item for item in invitations if item.status == "PENDING"]
        assert len(pending) <= 1
        tenants = list(db.scalars(select(ContractParticipant).where(
            ContractParticipant.contract_id == contract_id,
            ContractParticipant.role == ContractRole.TENANT,
        )))
        assert len(tenants) == int("accepted" in outcome)


def test_concurrent_upsert_never_exceeds_limit(concurrent_auth_engine, invitation_settings):
    engine = concurrent_auth_engine
    ready = Barrier(8, timeout=15)
    rules = ((InvitationRateScope.REDEEM_IP, IP, 3),)
    now = WINDOW_START

    def perform(_):
        with Session(engine) as db:
            ready.wait()
            try:
                consume_rate_limits(db, invitation_settings, rules, 900, now)
            except RateLimitedError:
                return False
            return True

    with ThreadPoolExecutor(max_workers=8) as pool:
        assert sum(pool.map(perform, range(8))) == 3
    with Session(engine) as db:
        assert db.scalars(select(InvitationRateLimit.requests_count)).one() == 3


@pytest.mark.parametrize("blocked_scope", [
    InvitationRateScope.REDEEM_USER,
    InvitationRateScope.REDEEM_PHONE,
    InvitationRateScope.REDEEM_IP,
])
def test_rate_limits_are_independent_and_reset_at_window_boundary(
    concurrent_auth_engine, invitation_settings, blocked_scope,
):
    subjects = {
        InvitationRateScope.REDEEM_USER: "user-1",
        InvitationRateScope.REDEEM_PHONE: RECIPIENT_PHONE,
        InvitationRateScope.REDEEM_IP: IP,
    }
    first = tuple((scope, subject, 1) for scope, subject in subjects.items())
    second = tuple(
        (scope, subject if scope == blocked_scope else f"{subject}-new", 1)
        for scope, subject in subjects.items()
    )
    with Session(concurrent_auth_engine) as db:
        consume_rate_limits(db, invitation_settings, first, 900, WINDOW_START)
        with pytest.raises(RateLimitedError) as blocked:
            consume_rate_limits(db, invitation_settings, second, 900, WINDOW_START)
        assert blocked.value.headers["Retry-After"] == "900"
        consume_rate_limits(
            db, invitation_settings, second, 900, WINDOW_START + timedelta(seconds=900),
        )


def test_purge_rate_limits_keeps_windows_newer_than_retention(
    concurrent_auth_engine, invitation_settings,
):
    rules = ((InvitationRateScope.REDEEM_IP, IP, 3),)
    with Session(concurrent_auth_engine) as db:
        consume_rate_limits(db, invitation_settings, rules, 900, WINDOW_START)
        end = WINDOW_START + timedelta(minutes=15)
        consume_rate_limits(db, invitation_settings, rules, 900, end)
        cutoff_date = end + timedelta(days=invitation_settings.rate_limit_retention_days)
        assert purge_rate_limits(db, invitation_settings, cutoff_date) == 1
        db.commit()
        assert db.scalars(select(InvitationRateLimit.window_start)).one() == end
