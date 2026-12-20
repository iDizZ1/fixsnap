from argparse import Namespace
from threading import Event

from app.scripts import background_workers
from app.scripts.worker_health import healthy, write_heartbeat


def test_heartbeat_rejects_missing_stale_invalid_and_future(tmp_path):
    path = tmp_path / "heartbeat.json"
    assert not healthy(path, "documents", 10, 100)
    for value in (None, 89, 101):
        write_heartbeat(path, "documents", value)
        assert not healthy(path, "documents", 10, 100)
    write_heartbeat(path, "documents", 90)
    assert healthy(path, "documents", 10, 100)
    assert not healthy(path, "notifications", 10, 100)
    path.write_text("invalid", encoding="utf-8")
    assert not healthy(path, "documents", 10, 100)


def test_failed_batch_does_not_refresh_heartbeat(monkeypatch, tmp_path):
    stopped = Event()
    path = tmp_path / "heartbeat.json"
    monkeypatch.setattr(background_workers, "Event", lambda: stopped)
    monkeypatch.setattr(background_workers.signal, "signal", lambda *_: None)
    calls = []
    monkeypatch.setattr(background_workers, "time", lambda: 100 if len(calls) == 1 else 120)

    def batch(*_args):
        calls.append(None)
        if len(calls) == 1:
            assert not healthy(path, "documents", 10, 100)
            return {"next_cursor": None, "more": True, "counts": {},
                    "metrics": {}, "errors": 0}, None
        stopped.set()
        return {"next_cursor": None, "more": False, "counts": {},
                "metrics": {}, "errors": 1}, None

    monkeypatch.setattr(background_workers, "run_child", batch)
    args = Namespace(job="documents", poll=True, stats=False, interval=0, heartbeat_file=path)
    assert background_workers.supervise(args) == 0
    assert healthy(path, "documents", 10, 100)
    assert not healthy(path, "documents", 10, 111)
