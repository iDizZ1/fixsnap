from fastapi.testclient import TestClient

from app.db.session import get_db
from app.integrations.otp.mailbox import TestMailboxProvider
from app.main import create_app
from app.modules.auth.config import AuthSettings
from app.modules.auth.dependencies import get_configured_auth_settings
from tests.acts.helpers import prepare_ready_act


def test_login_and_signature_share_mailbox(
    db_session, scenario, storage, storage_settings, media_settings,
    auth_settings, tmp_path, monkeypatch,
):
    root = tmp_path / "mailbox"
    root.mkdir(mode=0o700)
    phone = "+12025550101"
    scenario.owner.phone_e164 = phone
    db_session.commit()
    ready_act = prepare_ready_act(db_session, scenario, storage, storage_settings, media_settings)
    aliases = {"owner": phone}
    settings = AuthSettings.model_validate(auth_settings.model_dump() | {
        "otp_provider": "test_mailbox",
        "test_mailbox_enabled": True,
        "test_mailbox_aliases": aliases,
        "test_mailbox_root": root,
    })
    codes = iter((123, 456))
    monkeypatch.setattr("secrets.randbelow", lambda _: next(codes))
    mailbox = TestMailboxProvider(root, aliases)
    app = create_app()
    app.dependency_overrides[get_db] = lambda: db_session
    app.dependency_overrides[get_configured_auth_settings] = lambda: settings

    with TestClient(app) as client:
        login = "/api/v1/auth/sms"
        issued = client.post(f"{login}/challenges", json={"phone": phone})
        assert issued.status_code == 201
        login_id = issued.json()["challenge_id"]
        login_message = mailbox.read_latest("owner")
        assert login_message.code == "000123"
        verified = client.post(f"{login}/verify", json={
            "challenge_id": login_id, "code": login_message.code,
        })
        assert verified.status_code == 200
        token = verified.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}

        act = ready_act.act
        path = f"/api/v1/contracts/{scenario.contract.id}/acts/{act.id}"
        body = {"expected_sha256": act.sha256}
        issued = client.post(f"{path}/signature-challenges", headers=headers, json=body)
        assert issued.status_code == 201
        signature_message = mailbox.read_latest("owner")
        assert signature_message.code == "000456"
        signature_command = {
            **body, "challenge_id": issued.json()["challenge_id"], "accepted": True,
        }
        invalid = client.post(f"{path}/sign", headers=headers, json={
            **signature_command, "code": login_message.code,
        })
        assert invalid.status_code == 422
        signed = client.post(f"{path}/sign", headers=headers, json={
            **signature_command, "code": signature_message.code,
        })
        assert signed.status_code == 200
        assert len(signed.json()["act"]["signatures"]) == 1
        assert mailbox.read_latest("owner") is None
