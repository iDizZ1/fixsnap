"""Заголовки Media API и закрытие потока при отмене передачи."""

import logging
import re
from collections.abc import Iterator
from hashlib import sha256
from typing import BinaryIO
from uuid import UUID

from anyio import CancelScope
from fastapi import Request
from fastapi.responses import StreamingResponse
from sqlalchemy.exc import SQLAlchemyError
from starlette.concurrency import run_in_threadpool
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.core.error_handlers import error_response, handle_unexpected_error
from app.core.exceptions import ServiceUnavailableError
from app.integrations.storage.base import CHUNK_SIZE
from app.integrations.storage.exceptions import StorageError
from app.modules.media.config import CACHE_CONTROL

logger = logging.getLogger(__name__)
_MEDIA_PATH = re.compile(
    r"/api/v1/(?:media/[^/]+(?:/content)?|"
    r"contracts/[^/]+/inventory/(?:rooms|items)/[^/]+/photos|"
    r"contracts/[^/]+/inventory/(?:review|reviews)(?:/[^/]+)*|"
    r"contracts/[^/]+/checkout(?:/[^/]+)*|checkout-media/[^/]+/content|"
    r"contracts/[^/]+/inspections(?:/[^/]+)*|inspection-media/[^/]+/content|"
    r"contracts/[^/]+/maintenance(?:/[^/]+)*|maintenance-photos/[^/]+/content|"
    r"contracts/[^/]+/documents(?:/[^/]+)*|"
    r"notifications(?:/[^/]+)*|"
    r"contracts/[^/]+/acts(?:/[^/]+)*|review-evidence/[^/]+/content)/?"
)


class MediaResponseMiddleware:
    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http" or not _MEDIA_PATH.fullmatch(scope["path"]):
            await self.app(scope, receive, send)
            return
        started = False

        async def send_private(message: Message) -> None:
            nonlocal started
            if message["type"] == "http.response.start":
                started = True
                message["headers"] = [
                    (name, value) for name, value in message.get("headers", [])
                    if name.lower() != b"cache-control"
                ] + [(b"cache-control", CACHE_CONTROL.encode("ascii"))]
            await send(message)

        try:
            await self.app(scope, receive, send_private)
        except Exception as error:
            if started:
                raise
            logger.warning("Сбой приватного запроса до начала ответа: %s", type(error).__name__)
            if isinstance(error, SQLAlchemyError):
                response = error_response(503, "SERVICE_UNAVAILABLE", "Сервис временно недоступен")
            else:
                response = await handle_unexpected_error(Request(scope), error)
            await response(scope, receive, send_private)



def _close_stream(stream: BinaryIO, media_id: UUID) -> None:
    try:
        stream.close()
    except (StorageError, OSError):
        logger.warning("Не удалось закрыть поток фотографии %s", media_id)


class PhotoContentResponse(StreamingResponse):
    def __init__(
        self, stream: BinaryIO, *, media_id: UUID, size: int, content_type: str, extension: str,
        expected_sha256: str,
    ) -> None:
        self.stream = stream
        self.media_id = media_id
        self.expected_sha256 = expected_sha256
        self.digest = sha256()
        try:
            initial = self._read_chunk(size)
        except (StorageError, OSError):
            _close_stream(stream, media_id)
            logger.warning("Не удалось прочитать объект фотографии %s", media_id)
            raise ServiceUnavailableError() from None
        super().__init__(
            self._chunks(initial, size - len(initial)), media_type=content_type,
            headers={
                "Content-Length": str(size),
                "Content-Disposition": f'attachment; filename="photo-{media_id}.{extension}"',
                "X-Content-Type-Options": "nosniff",
            },
        )

    def _read_chunk(self, remaining: int) -> bytes:
        expected = min(CHUNK_SIZE, remaining)
        data = self.stream.read(expected)
        if len(data) < expected:
            partial = bytearray(data)
            while len(partial) < expected:
                chunk = self.stream.read(expected - len(partial))
                if not chunk:
                    raise OSError("Сохранённый объект закончился раньше ожидаемого")
                partial.extend(chunk)
            data = bytes(partial)
        if len(data) != expected:
            raise OSError("Размер сохранённого объекта отличается от метаданных")
        self.digest.update(data)
        if len(data) == remaining and (
            self.stream.read(1) or self.digest.hexdigest() != self.expected_sha256
        ):
            raise OSError("Сохранённый объект отличается от метаданных")
        return data

    def _chunks(self, initial: bytes, remaining: int) -> Iterator[bytes]:
        yield initial
        try:
            while remaining:
                data = self._read_chunk(remaining)
                remaining -= len(data)
                yield data
        except (StorageError, OSError):
            logger.warning("Прерван поток фотографии %s", self.media_id)
            raise OSError("Не удалось передать фотографию") from None

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        try:
            await super().__call__(scope, receive, send)
        finally:
            with CancelScope(shield=True):
                await run_in_threadpool(_close_stream, self.stream, self.media_id)
