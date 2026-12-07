import os
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from io import BytesIO
from threading import Barrier, Event

import pytest

from app.integrations.storage.exceptions import (
    EmptyFileError,
    FileTooLargeError,
    StorageAccessError,
    StorageObjectAlreadyExistsError,
    StorageObjectNotFoundError,
    StorageUnavailableError,
)
from tests.storage.helpers import CONTENT_TYPE, KEY, PAYLOAD, NonSeekable


def test_local_contract(local):
    source = NonSeekable(b"!" + PAYLOAD)
    assert source.read(1) == b"!"
    stored = local.put(KEY, source, content_type=CONTENT_TYPE, max_bytes=len(PAYLOAD))
    assert not source.closed
    assert stored.key == KEY
    assert stored.content_type == CONTENT_TYPE
    assert stored.size_bytes == len(PAYLOAD)
    assert stored.sha256 == sha256(PAYLOAD).hexdigest()
    assert local.exists(KEY)
    with local.open(KEY) as stream:
        assert stream.read() == PAYLOAD
    assert stream.closed
    local.delete(KEY)
    local.delete(KEY)
    assert not local.exists(KEY)
    with pytest.raises(StorageObjectNotFoundError):
        local.open(KEY)


@pytest.mark.parametrize(("payload", "error"), [
    (b"", EmptyFileError), (b"1234", FileTooLargeError),
])
def test_failed_copy_cleans_temporary_files(local, payload, error):
    with pytest.raises(error):
        local.put(KEY, BytesIO(payload), content_type=CONTENT_TYPE, max_bytes=3)
    assert not local.exists(KEY)
    assert list((local.root / "images").iterdir()) == []


def test_write_io_failure_is_safe_and_cleans_files(local, monkeypatch):
    def fail(_):
        raise OSError("sensitive source data or path")

    monkeypatch.setattr(os, "fsync", fail)
    with pytest.raises(StorageUnavailableError) as error:
        local.put(KEY, BytesIO(PAYLOAD), content_type=CONTENT_TYPE, max_bytes=len(PAYLOAD))
    assert "sensitive" not in str(error.value)
    assert list((local.root / "images").iterdir()) == []


def test_concurrent_put_preserves_winner(local):
    ready = Barrier(2, timeout=10)

    def put(payload):
        ready.wait()
        try:
            local.put(KEY, BytesIO(payload), content_type=CONTENT_TYPE, max_bytes=len(payload))
        except StorageObjectAlreadyExistsError:
            return None
        return payload

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(put, [b"first", b"second"]))
    winner, = (value for value in results if value is not None)
    with local.open(KEY) as stream:
        assert stream.read() == winner
    assert [file.name for file in (local.root / "images").iterdir()] == ["1a2b3c.jpg"]


def test_reader_sees_only_complete_files(local):
    copying, release = Event(), Event()

    class PausedSource(BytesIO):
        def read(self, size=-1):
            if self.tell() == 1:
                copying.set()
                if not release.wait(10):
                    raise RuntimeError("Чтение не было продолжено")
            return super().read(min(size, 1))

    with ThreadPoolExecutor(max_workers=1) as pool:
        future = pool.submit(
            local.put, KEY, PausedSource(PAYLOAD), content_type=CONTENT_TYPE, max_bytes=100,
        )
        try:
            assert copying.wait(10)
            assert not local.exists(KEY)
            with pytest.raises(StorageObjectNotFoundError):
                local.open(KEY)
        finally:
            release.set()
        future.result(timeout=10)
    with local.open(KEY) as stream:
        assert stream.read() == PAYLOAD


def test_reject_linked_directory(local, tmp_path):
    outside = tmp_path / "outside"
    outside.mkdir()
    victim = outside / "1a2b3c.jpg"
    victim.write_bytes(b"untouched")
    local.root.mkdir()
    link = local.root / "images"
    if os.name == "nt":
        # Junction создаётся без режима разработчика Windows.
        from _winapi import CreateJunction

        CreateJunction(str(outside), str(link))
    else:
        link.symlink_to(outside, target_is_directory=True)
    try:
        for operation in (local.open, local.exists, local.delete):
            with pytest.raises(StorageAccessError):
                operation(KEY)
        with pytest.raises(StorageAccessError):
            local.put(KEY, BytesIO(PAYLOAD), content_type=CONTENT_TYPE, max_bytes=len(PAYLOAD))
        assert victim.read_bytes() == b"untouched"
    finally:
        if os.name == "nt":
            link.rmdir()
        else:
            link.unlink()
