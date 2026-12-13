"""Ограниченный потоковый разбор одного файла и его метаданных."""

from collections.abc import Mapping
from typing import BinaryIO

from anyio import fail_after
from fastapi import Request
from pydantic import ValidationError
from python_multipart import MultipartParser
from python_multipart.exceptions import MultipartParseError
from python_multipart.multipart import parse_options_header
from starlette.concurrency import run_in_threadpool
from starlette.requests import ClientDisconnect

from app.core.exceptions import BusinessValidationError
from app.modules.media.config import EXTENSIONS, MAX_TEXT_PART_BYTES, MULTIPART_OVERHEAD
from app.modules.media.exceptions import MediaFileTooLargeError, UnsupportedMediaError
from app.modules.media.schemas import CommonUploadFields, UploadFields


class _Parts:
    def __init__(
        self, file: BinaryIO, max_file_bytes: int, field_names: set[str],
        text_limits: Mapping[str, int],
    ) -> None:
        self.field_names = field_names
        self.text_limits = text_limits
        self.file = file
        self.max_file_bytes = max_file_bytes
        self.file_size = 0
        self.file_seen = False
        self.mime: str | None = None
        self.fields: dict[str, str] = {}
        self.complete = False
        self.name = ""
        self.part = bytearray()
        self.headers: dict[bytes, bytes] = {}
        self.header_name = bytearray()
        self.header_value = bytearray()

    def on_part_begin(self) -> None:
        self.headers.clear()
        self.name = ""
        self.part.clear()

    def on_header_field(self, data: bytes, start: int, end: int) -> None:
        self.header_name.extend(data[start:end])

    def on_header_value(self, data: bytes, start: int, end: int) -> None:
        self.header_value.extend(data[start:end])

    def on_header_end(self) -> None:
        name = bytes(self.header_name).lower()
        if name in self.headers:
            raise BusinessValidationError("Заголовки части multipart повторяются")
        self.headers[name] = bytes(self.header_value)
        self.header_name.clear()
        self.header_value.clear()

    def on_headers_finished(self) -> None:
        disposition, params = parse_options_header(self.headers.get(b"content-disposition", b""))
        if disposition != b"form-data" or b"name" not in params:
            raise BusinessValidationError("Некорректная часть multipart")
        self.name = params[b"name"].decode("ascii")
        if self.name == "file" and b"filename" in params and not self.file_seen:
            self.file_seen = True
            mime, _ = parse_options_header(self.headers.get(b"content-type", b""))
            if mime and mime.lower() != b"application/octet-stream":
                declared = mime.decode("ascii").lower()
                if declared not in EXTENSIONS:
                    raise UnsupportedMediaError()
                self.mime = declared
        elif (
            self.name not in self.field_names
            or self.name in self.fields or b"filename" in params
        ):
            raise BusinessValidationError("Передано неизвестное или повторное поле multipart")

    def on_part_data(self, data: bytes, start: int, end: int) -> None:
        size = end - start
        if self.name == "file":
            self.file_size += size
            if self.file_size > self.max_file_bytes:
                raise MediaFileTooLargeError()
            self.file.write(data[start:end])
        else:
            if len(self.part) + size > self.text_limits.get(self.name, MAX_TEXT_PART_BYTES):
                raise MediaFileTooLargeError()
            self.part.extend(data[start:end])

    def on_part_end(self) -> None:
        if self.name != "file":
            self.fields[self.name] = self.part.decode("utf-8")

    def on_end(self) -> None:
        self.complete = True

    def parser(self, boundary: bytes) -> MultipartParser:
        return MultipartParser(boundary, {
            "on_part_begin": self.on_part_begin,
            "on_header_field": self.on_header_field,
            "on_header_value": self.on_header_value,
            "on_header_end": self.on_header_end,
            "on_headers_finished": self.on_headers_finished,
            "on_part_data": self.on_part_data,
            "on_part_end": self.on_part_end,
            "on_end": self.on_end,
        })


async def read_upload(
    request: Request, file: BinaryIO, max_file_bytes: int, timeout: int,
) -> tuple[UploadFields, str | None]:
    return await read_upload_fields(request, file, max_file_bytes, timeout, UploadFields, {})


async def read_upload_fields[Fields: CommonUploadFields](
    request: Request, file: BinaryIO, max_file_bytes: int, timeout: int,
    fields_model: type[Fields], text_limits: Mapping[str, int],
) -> tuple[Fields, str | None]:
    max_body_bytes = max_file_bytes + MULTIPART_OVERHEAD
    received = 0
    parts = _Parts(file, max_file_bytes, set(fields_model.model_fields), text_limits)
    try:
        media_type, params = parse_options_header(request.headers.get("content-type", ""))
        if media_type.lower() != b"multipart/form-data":
            raise UnsupportedMediaError()
        boundary = params.get(b"boundary", b"")
        if not 1 <= len(boundary) <= 70 or not boundary.isascii():
            raise BusinessValidationError("Некорректная граница multipart")
        lengths = request.headers.getlist("content-length")
        if lengths:
            if len(lengths) != 1 or not lengths[0].isascii() or not lengths[0].isdigit():
                raise BusinessValidationError("Некорректный размер запроса")
            if int(lengths[0]) > max_body_bytes:
                raise MediaFileTooLargeError()

        parser = parts.parser(boundary)
        with fail_after(timeout):
            async for chunk in request.stream():
                received += len(chunk)
                if received > max_body_bytes:
                    raise MediaFileTooLargeError()
                if chunk:
                    await run_in_threadpool(parser.write, chunk)
            await run_in_threadpool(parser.finalize)
        if not parts.complete or not parts.file_seen:
            raise BusinessValidationError("Передайте один файл в поле file")
        fields = fields_model.model_validate(parts.fields)
        await run_in_threadpool(file.seek, 0)
        return fields, parts.mime
    except TimeoutError:
        raise BusinessValidationError("Время приёма файла истекло") from None
    except (MultipartParseError, ValidationError, ValueError, ClientDisconnect):
        raise BusinessValidationError("Некорректные данные multipart") from None
