from uuid import UUID

from sqlalchemy import select

from app.main import create_app
from app.modules.acts.models import SignatureChallenge
from app.modules.auth.models import AuthChallenge
from tests.acts.helpers import headers_for


def test_act_api_full_flow(db_session, scenario, ready_act, auth_client, auth_settings):
    client, fake = auth_client
    act = ready_act.act
    prefix = f"/api/v1/contracts/{scenario.contract.id}/acts"
    url = f"{prefix}/{act.id}"
    owner = headers_for(db_session, auth_settings, scenario.owner.id)
    tenant = headers_for(db_session, auth_settings, scenario.tenant.id)
    outsider = headers_for(db_session, auth_settings, scenario.outsider.id)
    denied = client.get(url)
    assert denied.status_code == 401 and denied.headers["www-authenticate"] == "Bearer"
    assert denied.headers["cache-control"] == "private, no-store"
    denied = client.get(url, headers=outsider)
    assert denied.status_code == 404
    assert denied.headers["cache-control"] == "private, no-store"
    response = client.get(prefix, headers=tenant)
    assert response.status_code == 200, response.text
    assert response.json()["total"] == 1 and response.json()["items"][0]["id"] == str(act.id)
    response = client.get(url, headers=tenant)
    assert response.status_code == 200 and response.json()["sha256"] == act.sha256
    assert response.headers["cache-control"] == "private, no-store"
    prepared = client.post(f"{prefix}/move-in/prepare", headers=owner, json={
        "review_id": str(act.review_id), "expected_revision": act.inventory_revision,
    })
    assert prepared.status_code == 200 and prepared.json()["act"]["id"] == str(act.id)
    assert client.post(f"{prefix}/move-in/prepare", headers=tenant, json={
        "review_id": str(act.review_id), "expected_revision": act.inventory_revision,
    }).status_code == 403
    body = {"expected_sha256": act.sha256}
    for index, headers in enumerate((tenant, owner)):
        issued = client.post(f"{url}/signature-challenges", headers=headers, json=body)
        assert issued.status_code == 201, issued.text
        assert issued.headers["cache-control"] == "private, no-store"
        assert set(issued.json()) == {
            "challenge_id", "revision_id", "sha256", "expires_in", "resend_after",
        }
        code = fake.last_code
        command = {**body, "challenge_id": issued.json()["challenge_id"], "code": code}
        invalid = client.post(f"{url}/sign", headers=headers, json=command)
        assert invalid.status_code == 422
        assert invalid.headers["cache-control"] == "private, no-store"
        assert "input" not in invalid.json()["error"]["details"]
        if index == 0:
            limited = client.post(f"{url}/signature-challenges", headers=headers, json=body)
            assert limited.status_code == 429 and int(limited.headers["retry-after"]) > 0
        signed = client.post(f"{url}/sign", headers=headers, json={**command, "accepted": True})
        assert signed.status_code == 200, signed.text
        assert signed.headers["cache-control"] == "private, no-store"
        assert len(signed.json()["act"]["signatures"]) == index + 1
        challenge = db_session.get(SignatureChallenge, UUID(command["challenge_id"]))
        assert challenge.consumed_at is not None
        assert db_session.get(AuthChallenge, challenge.id) is None
        assert client.post(f"{url}/sign", headers=headers,
                           json={**command, "accepted": True}).status_code == 409
    assert signed.json()["act"]["state"] == "SIGNED"
    assert signed.json()["lifecycle_status"] == "ACTIVE"
    assert signed.json()["inventory_status"] == "LOCKED"
    assert client.post(f"{url}/revoke-signature", headers=owner, json=body).status_code == 409
    assert len(list(db_session.scalars(select(SignatureChallenge)))) == 2


def test_act_routes_and_error_models_are_registered():
    paths = create_app().openapi()["paths"]
    root = "/api/v1/contracts/{contract_id}/acts"
    for suffix, method in (
        ("", "get"), ("/move-in/prepare", "post"), ("/{revision_id}", "get"),
        ("/{revision_id}/signature-challenges", "post"), ("/{revision_id}/sign", "post"),
        ("/{revision_id}/revoke-signature", "post"),
    ):
        operation = paths[root + suffix][method]
        assert {"401", "403", "404", "409", "422", "429", "503"} <= set(operation["responses"])
        assert operation["security"]
