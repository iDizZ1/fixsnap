from concurrent.futures import ThreadPoolExecutor

from sqlalchemy import func

from app.modules.documents.config import DocumentSettings
from app.modules.documents.models import ActDocument
from app.scripts.documents import backfill, retry, stats


def test_only_one_retry(signed):
    factory, uid = signed
    assert not backfill(factory, 10, apply=True)["created"]
    with factory.begin() as db:
        doc = db.get(ActDocument, uid)
        doc.state, doc.available_at, doc.failed_at = "FAILED", None, func.now()
        doc.generation_attempts = doc.generation_cycle_attempts = 5
    assert stats(factory)["FAILED"] == 1
    with ThreadPoolExecutor(2) as pool:
        results = pool.map(lambda _: retry(factory, uid, DocumentSettings()), range(2))
        assert sorted(results) == [False, True]
    with factory() as db:
        doc = db.get(ActDocument, uid)
        assert doc.retry_cycle == 1
        assert doc.generation_cycle_attempts == 0 and doc.generation_attempts == 5
