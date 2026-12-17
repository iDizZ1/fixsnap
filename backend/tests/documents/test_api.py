from hashlib import sha256
from uuid import uuid4

from sqlalchemy import select

from app.db.session import get_db
from app.modules.acts.models import ActSignature
from app.modules.documents.models import ActDocument
from app.modules.documents.worker import run_one
from app.modules.media.router import get_storage_factory
from tests.acts.helpers import headers_for
from tests.inventory.helpers import make_user


def test_private_documents(signed, storage, auth_client, auth_settings, monkeypatch):
    factory, uid = signed
    client, _ = auth_client
    with factory() as db:
        doc = db.get(ActDocument, uid)
        cid = doc.render_manifest["contract_id"]
        rid = doc.act_revision_id
        users = db.scalars(select(ActSignature.user_id)).all()
        owner, tenant = [headers_for(db, auth_settings, user) for user in users]
        outsider = headers_for(db, auth_settings, make_user(db, "+79999111885").id)

    def session():
        with factory() as db:
            yield db

    client.app.dependency_overrides[get_db] = session
    client.app.dependency_overrides[get_storage_factory] = lambda: lambda: storage
    base = f"/api/v1/contracts/{cid}"
    url = f"{base}/documents/{uid}"
    post = f"{base}/acts/{rid}/documents"
    body = {"template_version": "move-in-v1"}
    for headers, status in (({}, 401), (outsider, 404)):
        response = client.get(url, headers=headers)
        assert response.status_code == status
        assert "no-store" in response.headers["cache-control"]
    assert client.get(url + "/content", headers=owner).status_code == 409
    assert client.get(f"{base}/documents/{uuid4()}", headers=owner).status_code == 404
    assert client.post(post, headers=owner, json={**body, "extra": 1}).status_code == 422
    response = client.post(post, headers=owner, json=body)
    assert response.status_code == 202 and response.headers["location"] == url
    page = client.get(base + "/documents?offset=5", headers=tenant).json()
    assert page["total"] == 1 and page["items"] == []
    assert run_one(factory, storage) == "READY"
    response = client.post(post, headers=tenant, json=body)
    assert response.status_code == 200
    meta = response.json()
    assert "storage_key" not in meta and meta["id"] == str(uid)
    page = client.get(base + "/documents?state=READY", headers=owner).json()
    assert page["items"] == [meta]
    for headers in (owner, tenant):
        response = client.get(meta["content_url"], headers=headers)
        assert response.status_code == 200
        assert sha256(response.content).hexdigest() == meta["pdf_sha256"]
        assert response.headers["content-type"] == "application/pdf"
        assert response.headers["x-content-type-options"] == "nosniff"
    monkeypatch.setattr(storage, "open", lambda key: None)
    assert client.get(meta["content_url"], headers=owner).status_code == 503
    assert client.get(url, headers=owner).json()["state"] == "READY"
