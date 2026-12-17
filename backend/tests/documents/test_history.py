from datetime import UTC, datetime
from hashlib import sha256
from io import BytesIO

import pytest
from pypdf import PdfReader
from sqlalchemy import select

from app.modules.acts.models import ActRevision, ActSignature
from app.modules.documents.exceptions import Unsigned
from app.modules.documents.models import ActDocument, DocumentStorageAttempt
from app.modules.documents.sources import checked_snapshot, enqueue_signed_act
from app.modules.documents.templates import TEMPLATES, fingerprint
from app.modules.documents.worker import run_one
from app.modules.users.models import User


def test_history_and_template_upgrade(signed, storage, monkeypatch):
    factory, uid = signed
    with factory.begin() as db:
        user = db.scalar(select(User).join(ActSignature, ActSignature.user_id == User.id)
                         .where(ActSignature.role == "OWNER"))
        user.full_name = "Новое имя"
        user.deactivated_at = datetime.now(UTC)
        rid = db.get(ActDocument, uid).act_revision_id
    assert run_one(factory, storage) == "READY"
    with factory() as db:
        doc = db.get(ActDocument, uid)
        attempt = db.get(DocumentStorageAttempt, doc.final_attempt_id)
        key, digest = attempt.storage_key, attempt.expected_sha256
    with storage.open(key) as stream:
        text = "".join(page.extract_text() for page in PdfReader(stream).pages)
    assert "Тестовый Владелец" in text and "Новое имя" not in text
    version = "move-in-v2"
    monkeypatch.setitem(TEMPLATES, version, ("MOVE_IN", fingerprint(version)))
    with factory.begin() as db:
        assert enqueue_signed_act(db, rid, version).id != uid
        assert enqueue_signed_act(db, rid, "move-in-v1").id == uid
    assert run_one(factory, storage) == "READY"
    with storage.open(key) as stream:
        assert sha256(stream.read()).hexdigest() == digest


def test_detect_source_changes(signed):
    factory, uid = signed
    with factory() as db, db.no_autoflush:
        doc = db.get(ActDocument, uid)
        doc.render_manifest = {**doc.render_manifest, "issued_at": "подмена"}
        with pytest.raises(Unsigned):
            checked_snapshot(db, doc)
        db.refresh(doc)
        revision = db.get(ActRevision, doc.act_revision_id)
        revision.snapshot = {**revision.snapshot, "consent_text": "подмена"}
        with pytest.raises(Unsigned):
            checked_snapshot(db, doc)


def test_corrupt_original(signed, storage, monkeypatch):
    factory, uid = signed
    monkeypatch.setattr(storage, "open", lambda _: BytesIO(b"invalid"))
    assert run_one(factory, storage) == "FAILED"
    with factory() as db:
        assert db.get(ActDocument, uid).last_error_code == "ASSET_MISMATCH"
        assert db.scalar(select(DocumentStorageAttempt)) is None
