from hashlib import sha256
from io import BytesIO
from uuid import uuid4

import pytest
from anyio import run
from starlette.requests import ClientDisconnect

from app.core.exceptions import ServiceUnavailableError
from app.integrations.storage.base import CHUNK_SIZE
from app.modules.media.http import PhotoContentResponse


def _response(stream, size, *, digest=None):
    return PhotoContentResponse(
        stream, media_id=uuid4(), size=size, content_type="image/jpeg", extension="jpg",
        expected_sha256=digest or sha256(stream.getvalue()).hexdigest(),
    )


def test_closes_stream_if_send_fails_before_iteration():
    stream = BytesIO(b"some data")
    response = _response(stream, 9)

    async def receive():
        return {"type": "http.disconnect"}

    async def send(message):
        assert message["type"] == "http.response.start"
        raise OSError("Передача прервана")

    with pytest.raises(ClientDisconnect):
        run(response, {"type": "http", "asgi": {"spec_version": "2.4"}}, receive, send)
    assert stream.closed


def test_closes_stream_if_read_fails_after_headers():
    class FirstChunkOnly(BytesIO):
        def read(self, size=-1):
            if self.tell() > 0:
                raise OSError("Ошибка хранилища")
            return super().read(size)

    stream = FirstChunkOnly(b"x" * CHUNK_SIZE + b"abc")
    response = _response(stream, CHUNK_SIZE + 3)
    messages = []

    async def receive():
        return {"type": "http.disconnect"}

    async def send(message):
        messages.append(message)

    with pytest.raises(ClientDisconnect):
        run(response, {"type": "http", "asgi": {"spec_version": "2.4"}}, receive, send)
    assert messages[0]["status"] == 200
    assert messages[-1]["more_body"]
    assert stream.closed


@pytest.mark.parametrize(("size", "digest"), [(1, None), (100, None), (10, "a" * 64)])
def test_inconsistent_small_object_fails_before_headers_and_closes_stream(size, digest):
    stream = BytesIO(b"wrong size")
    with pytest.raises(ServiceUnavailableError):
        _response(stream, size, digest=digest)
    assert stream.closed
