from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from threading import Barrier
from uuid import UUID

import pytest
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.exceptions import AppError
from app.modules.acts import challenges, schemas, service, signing
from app.modules.acts.models import ActRevision, ActSignature, SignatureChallenge
from app.modules.auth.config import AuthSettings
from app.modules.auth.dependencies import get_configured_auth_settings
from app.modules.auth.router import get_otp_provider
from app.modules.documents.models import ActDocument
from tests.acts.helpers import IP, headers_for, issue, prepare_ready_act
from tests.inventory.helpers import make_scenario
from tests.test_demo_otp_auth import AUTH, verify


def _set_demo_phones(db, scenario, settings):
    scenario.owner.phone_e164 = settings.demo_owner_phone.get_secret_value()
    scenario.tenant.phone_e164 = settings.demo_tenant_phone.get_secret_value()
    scenario.outsider.phone_e164 = "+12025550103"
    db.commit()


@pytest.fixture
def demo_act(db_session, scenario, storage, storage_settings, media_settings, demo_settings):
    _set_demo_phones(db_session, scenario, demo_settings)
    return prepare_ready_act(db_session, scenario, storage, storage_settings, media_settings).act


def _url(scenario, act):
    return f"/api/v1/contracts/{scenario.contract.id}/acts/{act.id}"


def _login(client, phone, settings):
    response = client.post(f"{AUTH}/sms/challenges", json={"phone": phone})
    assert response.status_code == 201
    challenge_id = response.json()["challenge_id"]
    response = verify(client, challenge_id, settings.demo_code_pair("login")[0])
    assert response.status_code == 200
    return {"Authorization": f"Bearer {response.json()['access_token']}"}, challenge_id


def _issue(client, url, headers, act):
    response = client.post(
        f"{url}/signature-challenges", headers=headers, json={"expected_sha256": act.sha256},
    )
    assert response.status_code == 201
    assert response.headers["cache-control"] == "private, no-store"
    assert set(response.json()) == {
        "challenge_id", "revision_id", "sha256", "expires_in", "resend_after",
    }
    return UUID(response.json()["challenge_id"])


def _sign(client, url, headers, act, challenge, code, **changes):
    return client.post(f"{url}/sign", headers=headers, json={
        "challenge_id": str(challenge), "expected_sha256": act.sha256,
        "accepted": True, "code": code, **changes,
    })


def _age(db, challenge, settings):
    row = db.get(SignatureChallenge, challenge)
    row.created_at -= timedelta(seconds=settings.otp_resend_seconds + 1)
    db.commit()


def test_demo_two_users_sign_with_distinct_purpose_and_rotated_code(
    db_session, scenario, demo_act, demo_client, demo_settings, caplog,
):
    act = demo_act
    url = _url(scenario, act)
    first, second = demo_settings.demo_code_pair("signature")
    login_code = demo_settings.demo_code_pair("login")[0]
    owner, owner_login = _login(demo_client, scenario.owner.phone_e164, demo_settings)
    tenant, _ = _login(demo_client, scenario.tenant.phone_e164, demo_settings)
    outsider = headers_for(db_session, demo_settings, scenario.outsider.id)
    body = {"expected_sha256": act.sha256}
    assert demo_client.post(
        f"{url}/signature-challenges", headers=outsider, json=body,
    ).status_code == 404

    old = _issue(demo_client, url, owner, act)
    limited = demo_client.post(f"{url}/signature-challenges", headers=owner, json=body)
    assert limited.status_code == 429 and int(limited.headers["Retry-After"]) > 0
    denied = _sign(demo_client, url, tenant, act, old, first)
    assert denied.status_code == 422 and denied.json()["error"]["code"] == "INVALID_SIGNATURE_CODE"
    wrong = _sign(demo_client, url, owner, act, old, login_code)
    assert wrong.status_code == 422 and wrong.json()["error"]["code"] == "INVALID_SIGNATURE_CODE"
    assert _sign(demo_client, url, owner, act, owner_login, first).status_code == 422
    assert verify(demo_client, old, first).status_code == 422
    assert _sign(
        demo_client, url, owner, act, old, first, expected_sha256="0" * 64,
    ).status_code == 409
    assert _sign(demo_client, url, owner, act, old, first, accepted=False).status_code == 422
    _age(db_session, old, demo_settings)
    new = _issue(demo_client, url, owner, act)
    assert old != new and db_session.get(SignatureChallenge, old).invalidated_at is not None
    assert _sign(demo_client, url, owner, act, old, first).status_code == 422
    assert _sign(demo_client, url, owner, act, new, first).status_code == 422
    signed = _sign(demo_client, url, owner, act, new, second)
    assert signed.status_code == 200 and len(signed.json()["act"]["signatures"]) == 1
    assert _sign(demo_client, url, owner, act, new, second).status_code == 409

    tenant_challenge = _issue(demo_client, url, tenant, act)
    signed = _sign(demo_client, url, tenant, act, tenant_challenge, first)
    assert signed.status_code == 200 and signed.json()["act"]["state"] == "SIGNED"
    assert signed.json()["lifecycle_status"] == "ACTIVE"
    assert signed.json()["inventory_status"] == "LOCKED"
    assert len(signed.json()["act"]["signatures"]) == 2
    assert all(db_session.get(SignatureChallenge, ch).consumed_at for ch in (new, tenant_challenge))
    assert _sign(demo_client, url, tenant, act, tenant_challenge, first).status_code == 409
    document = db_session.scalar(select(ActDocument).where(ActDocument.act_revision_id == act.id))
    assert document is not None and document.state == "QUEUED"
    assert all(value not in caplog.text for value in (
        first, second, login_code, scenario.owner.phone_e164, scenario.tenant.phone_e164,
        owner["Authorization"], tenant["Authorization"],
    ))


@pytest.mark.parametrize("failure", ["expired", "attempts", "revoked", "revision"])
def test_demo_signature_rejects_ineligible_challenge(
    db_session, scenario, demo_act, demo_client, demo_settings, failure,
):
    act = demo_act
    url = _url(scenario, act)
    owner = headers_for(db_session, demo_settings, scenario.owner.id)
    tenant = headers_for(db_session, demo_settings, scenario.tenant.id)
    code = demo_settings.demo_code_pair("signature")[0]
    target = _issue(demo_client, url, tenant, act)
    row = db_session.get(SignatureChallenge, target)
    if failure == "expired":
        elapsed = timedelta(seconds=demo_settings.otp_ttl_seconds + 1)
        row.created_at -= elapsed
        row.expires_at -= elapsed
        db_session.commit()
    elif failure == "attempts":
        for _ in range(demo_settings.otp_max_attempts):
            response = _sign(
                demo_client, url, tenant, act, target, demo_settings.demo_code_pair("login")[1],
            )
            assert response.status_code == 422
        assert row.attempts_used == row.max_attempts and row.invalidated_at is not None
    elif failure == "revoked":
        owner_challenge = _issue(demo_client, url, owner, act)
        assert _sign(demo_client, url, owner, act, owner_challenge, code).status_code == 200
        revoked = demo_client.post(
            f"{url}/revoke-signature", headers=owner, json={"expected_sha256": act.sha256},
        )
        assert revoked.status_code == 200 and row.invalidated_at is not None
    else:
        scenario.property.address_line = "Другая синтетическая квартира"
        db_session.commit()
        update = service.prepare_move_in(
            db_session, scenario.owner.id, scenario.contract.id,
            schemas.PrepareCommand(
                review_id=act.review_id, expected_revision=act.inventory_revision,
            ),
        ).act
        assert update.id != act.id and update.sha256 != act.sha256
        assert _sign(
            demo_client, _url(scenario, update), tenant, update, target, code,
        ).status_code == 422
        assert row.invalidated_at is not None
    denied = _sign(demo_client, url, tenant, act, target, code)
    assert denied.status_code == (409 if failure in ("revoked", "revision") else 422)
    assert row.consumed_at is None


def _without_tenant(settings):
    # Вторая разрешённая роль конфигурации не меняет фактического участия в договоре.
    return AuthSettings(**(settings.model_dump() | {
        "demo_tenant_phone": "+12025550104", "send_phone_limit": 1,
    }), _env_file=None)


def test_demo_signature_outside_allowlist_does_not_create_challenge(
    db_session, scenario, demo_act, demo_client, demo_settings,
):
    settings = _without_tenant(demo_settings)
    demo_client.app.dependency_overrides[get_configured_auth_settings] = lambda: settings
    tenant = headers_for(db_session, settings, scenario.tenant.id)
    path = f"{_url(scenario, demo_act)}/signature-challenges"
    body = {"expected_sha256": demo_act.sha256}
    denied = demo_client.post(path, headers=tenant, json=body)
    assert denied.status_code == 422 and denied.json()["error"]["code"] == "VALIDATION_ERROR"
    limited = demo_client.post(path, headers=tenant, json=body)
    assert limited.status_code == 429 and int(limited.headers["Retry-After"]) > 0
    assert db_session.scalar(select(func.count()).select_from(SignatureChallenge)) == 0


def test_demo_signature_outside_allowlist_cannot_consume_existing_challenge(
    db_session, scenario, demo_act, demo_client, demo_settings, auth_settings,
):
    act = demo_act
    previous = issue(db_session, scenario.tenant.id, scenario.contract.id, act, auth_settings)
    settings = _without_tenant(demo_settings)
    demo_client.app.dependency_overrides[get_configured_auth_settings] = lambda: settings
    tenant = headers_for(db_session, settings, scenario.tenant.id)
    denied = _sign(
        demo_client, _url(scenario, act), tenant, act, previous.challenge_id, previous.code,
    )
    assert denied.status_code == 422 and denied.json()["error"]["code"] == "VALIDATION_ERROR"
    row = db_session.get(SignatureChallenge, previous.challenge_id)
    assert row.consumed_at is None and row.invalidated_at is None
    assert db_session.scalar(select(func.count()).select_from(ActSignature)) == 0


@pytest.mark.parametrize("same_actor", [True, False])
def test_demo_concurrent_signing(
    concurrent_auth_engine, storage, storage_settings, media_settings, demo_settings, same_actor,
):
    engine = concurrent_auth_engine
    with Session(engine) as db:
        scenario = make_scenario(db)
        _set_demo_phones(db, scenario, demo_settings)
        act = prepare_ready_act(db, scenario, storage, storage_settings, media_settings).act
        contract_id = scenario.contract.id
        actors = (scenario.owner.id,) if same_actor else (scenario.owner.id, scenario.tenant.id)
        attempts = []
        for actor in actors:
            issued = challenges.request_signature_code(
                db, actor, contract_id, act.id, schemas.RevisionCommand(expected_sha256=act.sha256),
                demo_settings, get_otp_provider(demo_settings), IP,
            )
            attempts.append((actor, schemas.SignCommand(
                challenge_id=issued.challenge_id, expected_sha256=act.sha256,
                code=demo_settings.demo_code_pair("signature")[0], accepted=True,
            )))
        if same_actor:
            attempts.append(attempts[0])

    start = Barrier(2, timeout=15)

    def perform(attempt):
        actor, body = attempt
        with Session(engine) as db:
            start.wait()
            try:
                result = signing.sign_act(db, actor, contract_id, act.id, body, demo_settings, IP)
                return result.act.state
            except AppError as error:
                return error.code

    with ThreadPoolExecutor(max_workers=2) as pool:
        outcomes = list(pool.map(perform, attempts))
    expected = {"PREPARED", "INVALID_STATE"} if same_actor else {"PREPARED", "SIGNED"}
    assert set(outcomes) == expected
    with Session(engine) as db:
        assert db.scalar(select(func.count()).select_from(ActSignature)) == (1 if same_actor else 2)
        assert db.scalar(select(func.count()).select_from(ActDocument)) == (0 if same_actor else 1)
        assert db.get(ActRevision, act.id).state == ("PREPARED" if same_actor else "SIGNED")
        assert all(
            db.get(SignatureChallenge, body.challenge_id).consumed_at for _, body in attempts
        )
