from pypdf import PdfReader
from sqlalchemy import select
from sqlalchemy.orm import sessionmaker

from app.modules.documents.models import ActDocument, DocumentStorageAttempt
from app.modules.documents.worker import run_one
from tests.acts.helpers import sign
from tests.checkout import test_postgres as checkout

assets = checkout.assets
scheduled = checkout.scheduled
started = checkout.started
submitted = checkout.submitted
ready = checkout.ready


def test_signed_checkout(ready, storage, auth_settings):
    engine, owner, tenant, cid, act, codes = ready
    factory = sessionmaker(engine)
    with factory() as db:
        sign(db, owner, cid, act, auth_settings, codes[0])
        sign(db, tenant, cid, act, auth_settings, codes[1])
    for _ in range(2):
        assert run_one(factory, storage) == "READY"
    with factory() as db:
        doc = db.scalar(select(ActDocument).filter_by(act_revision_id=act.id))
        assert doc.template_version == "move-out-v1"
        key = db.get(DocumentStorageAttempt, doc.final_attempt_id).storage_key
    with storage.open(key) as file:
        text = "".join(page.extract_text() for page in PdfReader(file).pages)
    assert "Акт выезда" in text and "Расчётный возврат" in text
