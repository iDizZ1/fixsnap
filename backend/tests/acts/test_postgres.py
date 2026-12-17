from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import pytest
from alembic.config import Config
from sqlalchemy import func, select
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import Session

from alembic import command
from app.core.config import BACKEND_DIR
from app.core.exceptions import AppError
from app.modules.acts import schemas, signing
from app.modules.acts.models import ActRevision, ActSignature, SignatureChallenge
from app.modules.contracts.models import Contract
from app.modules.inventory.models import Inventory
from app.modules.reviews import service as reviews
from app.modules.reviews.schemas import ReturnCommand
from tests.acts.helpers import IP, issue, prepare_ready_act, sign
from tests.inventory.helpers import make_scenario


def _prepare_committed(engine, storage, storage_settings, media_settings, auth_settings):
    with Session(engine) as db:
        scenario = make_scenario(db)
        ready = prepare_ready_act(db, scenario, storage, storage_settings, media_settings)
        ids = scenario.owner.id, scenario.tenant.id, scenario.contract.id, scenario.inventory.id
        return ids, ready.act, [issue(db, actor, ids[2], ready.act, auth_settings)
                                for actor in ids[:2]]


def test_two_signatures_concurrently_commit_one_activation(concurrent_auth_engine, storage,
                                                          storage_settings, media_settings,
                                                          auth_settings):
    engine = concurrent_auth_engine
    ids, act, codes = _prepare_committed(engine, storage, storage_settings, media_settings,
                                         auth_settings)
    owner_id, tenant_id, contract_id, inventory_id = ids
    start = Barrier(2, timeout=15)

    def run(actor_id, body):
        with Session(engine) as db:
            start.wait()
            return signing.sign_act(db, actor_id, contract_id, act.id, body, auth_settings, IP)

    with ThreadPoolExecutor(max_workers=2) as pool:
        first = pool.submit(run, owner_id, codes[0])
        second = pool.submit(run, tenant_id, codes[1])
        results = first.result(20), second.result(20)
    assert {result.act.state for result in results} == {"PREPARED", "SIGNED"}
    with Session(engine) as db:
        assert db.get(Contract, contract_id).lifecycle_status == "ACTIVE"
        assert db.get(Inventory, inventory_id).revision == act.inventory_revision + 1
        assert db.get(Inventory, inventory_id).status == "LOCKED"
        assert db.get(ActRevision, act.id).state == "SIGNED"
        assert db.scalar(select(func.count()).select_from(ActSignature)) == 2
        assert all(db.get(SignatureChallenge, body.challenge_id).consumed_at for body in codes)


def test_first_signature_and_return_to_draft_are_serialized(concurrent_auth_engine, storage,
                                                         storage_settings, media_settings,
                                                         auth_settings):
    engine = concurrent_auth_engine
    ids, act, codes = _prepare_committed(engine, storage, storage_settings, media_settings,
                                         auth_settings)
    owner_id, tenant_id, contract_id, inventory_id = ids
    start = Barrier(2, timeout=15)

    def sign_tenant():
        with Session(engine) as db:
            start.wait()
            try:
                signing.sign_act(db, tenant_id, contract_id, act.id, codes[1], auth_settings, IP)
                return "SIGNED_FIRST"
            except AppError as error:
                return error.code

    def return_owner():
        with Session(engine) as db:
            start.wait()
            try:
                reviews.return_to_draft(db, owner_id, contract_id, ReturnCommand(
                    review_id=act.review_id, expected_revision=act.inventory_revision,
                    reason="Нужно исправление",
                ))
                return "RETURNED"
            except AppError as error:
                return error.code

    with ThreadPoolExecutor(max_workers=2) as pool:
        first, second = pool.submit(sign_tenant), pool.submit(return_owner)
        outcomes = first.result(20), second.result(20)
    assert outcomes in {("SIGNED_FIRST", "ACT_FROZEN"),
                        ("ACT_REVISION_CONFLICT", "RETURNED"),
                        ("PERMISSION_DENIED", "RETURNED")}
    with Session(engine) as db:
        inventory = db.get(Inventory, inventory_id)
        count = db.scalar(select(func.count()).select_from(ActSignature))
        if outcomes[0] == "SIGNED_FIRST":
            assert inventory.status == "IN_REVIEW" and count == 1
            assert inventory.revision == act.inventory_revision
        else:
            assert inventory.status == "DRAFT" and count == 0
            assert inventory.revision == act.inventory_revision + 1
            assert db.get(SignatureChallenge, codes[1].challenge_id).consumed_at is None


@pytest.mark.parametrize("second_signs", [False, True])
@pytest.mark.usefixtures("before_documents")
def test_downgrade_refuses_to_delete_active_signatures(concurrent_auth_engine, storage,
                                                     storage_settings, media_settings,
                                                     auth_settings, second_signs):
    engine = concurrent_auth_engine
    ids, act, codes = _prepare_committed(engine, storage, storage_settings, media_settings,
                                         auth_settings)
    with Session(engine) as db:
        sign(db, ids[0], ids[2], act, auth_settings, codes[0])
        if second_signs:
            sign(db, ids[1], ids[2], act, auth_settings, codes[1])
    with engine.connect() as connection:
        transaction = connection.begin()
        config = Config(str(BACKEND_DIR / "alembic.ini"))
        config.attributes["connection"] = connection
        try:
            with pytest.raises(DBAPIError, match="Cannot downgrade acts with active signatures"):
                command.downgrade(config, "0005_reviews")
        finally:
            transaction.rollback()
    with Session(engine) as db:
        assert db.get(ActRevision, act.id) is not None
        assert db.scalar(select(func.count()).select_from(ActSignature)) == (
            2 if second_signs else 1
        )


def test_second_signature_races_revocation(concurrent_auth_engine, storage, storage_settings,
                                           media_settings, auth_settings):
    engine = concurrent_auth_engine
    ids, act, codes = _prepare_committed(engine, storage, storage_settings, media_settings,
                                         auth_settings)
    owner_id, tenant_id, contract_id, inventory_id = ids
    with Session(engine) as db:
        sign(db, owner_id, contract_id, act, auth_settings, codes[0])
    start = Barrier(2, timeout=15)

    def finalize():
        with Session(engine) as db:
            start.wait()
            try:
                return sign(db, tenant_id, contract_id, act, auth_settings, codes[1]).act.state
            except AppError as error:
                return error.code

    def revoke():
        with Session(engine) as db:
            start.wait()
            try:
                return signing.revoke_first_signature(
                    db, owner_id, contract_id, act.id,
                    schemas.RevisionCommand(expected_sha256=act.sha256),
                ).act.state
            except AppError as error:
                return error.code

    with ThreadPoolExecutor(max_workers=2) as pool:
        first, second = pool.submit(finalize), pool.submit(revoke)
        outcomes = first.result(20), second.result(20)
    assert outcomes in {("SIGNED", "ACT_REVISION_CONFLICT"),
                        ("ACT_REVISION_CONFLICT", "SUPERSEDED")}
    with Session(engine) as db:
        inventory = db.get(Inventory, inventory_id)
        active_count = db.scalar(select(func.count()).select_from(ActSignature).where(
            ActSignature.revoked_at.is_(None),
        ))
        if outcomes[0] == "SIGNED":
            assert inventory.status == "LOCKED" and active_count == 2
        else:
            assert inventory.status == "IN_REVIEW" and active_count == 0
            assert db.get(SignatureChallenge, codes[1].challenge_id).invalidated_at is not None


def test_migration_round_trip_preserves_review_and_contract(concurrent_auth_engine, storage,
                                                          storage_settings, media_settings,
                                                          auth_settings):
    from app.modules.reviews.models import InventoryReview

    engine = concurrent_auth_engine
    ids, act, _ = _prepare_committed(engine, storage, storage_settings, media_settings,
                                     auth_settings)
    with engine.begin() as connection:
        config = Config(str(BACKEND_DIR / "alembic.ini"))
        config.attributes["connection"] = connection
        command.downgrade(config, "0005_reviews")
        command.upgrade(config, "0006_acts")
    with Session(engine) as db:
        assert db.get(Contract, ids[2]).lifecycle_status == "DRAFT"
        assert db.get(Inventory, ids[3]).revision == act.inventory_revision
        assert db.get(InventoryReview, act.review_id).state == "OPEN"
        # На 0006 у редакций ещё нет полей выезда. Проверяем только исторический ID.
        assert db.scalar(select(ActRevision.id).where(ActRevision.id == act.id)) is None


def test_two_drafts_of_one_property_cannot_both_activate(concurrent_auth_engine, storage,
                                                        storage_settings, media_settings,
                                                        auth_settings):
    from dataclasses import replace

    from tests.inventory.helpers import make_contract, make_item, make_room, make_user

    engine = concurrent_auth_engine
    attempts = []
    with Session(engine) as db:
        first = make_scenario(db)
        second_tenant = make_user(db, "+79990000404")
        second_contract = make_contract(db, first.property, first.outsider, tenant=second_tenant)
        second_room = make_room(db, second_contract.inventory, first.outsider)
        second_item = make_item(db, second_room, first.outsider)
        other_room = make_room(db, second_contract.inventory, first.outsider, "Спальня")
        other_item = make_item(db, other_room, first.outsider)
        second = replace(first, owner=first.outsider, tenant=second_tenant,
                         contract=second_contract, inventory=second_contract.inventory,
                         room=second_room, item=second_item, other_room=other_room,
                         other_item=other_item)
        for scenario in (first, second):
            ready = prepare_ready_act(db, scenario, storage, storage_settings, media_settings)
            act = ready.act
            sign(db, scenario.owner.id, scenario.contract.id, act, auth_settings)
            body = issue(db, scenario.tenant.id, scenario.contract.id, act, auth_settings)
            attempts.append((scenario.tenant.id, scenario.contract.id, act, body))
    start = Barrier(2, timeout=15)

    def activate(attempt):
        actor, contract_id, act, body = attempt
        with Session(engine) as db:
            start.wait()
            try:
                return sign(db, actor, contract_id, act, auth_settings, body).act.state
            except AppError as error:
                return error.code

    with ThreadPoolExecutor(max_workers=2) as pool:
        jobs = [pool.submit(activate, attempt) for attempt in attempts]
        outcomes = [job.result(20) for job in jobs]
    assert set(outcomes) == {"SIGNED", "CURRENT_CONTRACT_EXISTS"}
    with Session(engine) as db:
        assert db.scalar(select(func.count()).select_from(Contract).where(
            Contract.lifecycle_status == "ACTIVE",
        )) == 1
        assert db.scalar(select(func.count()).select_from(ActSignature)) == 3
        for attempt, outcome in zip(attempts, outcomes, strict=True):
            _, contract_id, act, body = attempt
            contract = db.get(Contract, contract_id)
            if outcome == "SIGNED":
                assert contract.inventory.status == "LOCKED"
                assert db.get(SignatureChallenge, body.challenge_id).consumed_at is not None
            else:
                assert contract.inventory.status == "IN_REVIEW"
                assert contract.inventory.revision == act.inventory_revision
                assert db.get(SignatureChallenge, body.challenge_id).consumed_at is None
