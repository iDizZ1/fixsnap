import re
from dataclasses import dataclass
from hashlib import sha256
from typing import BinaryIO, Protocol

from app.integrations.storage.exceptions import (
    EmptyFileError,
    FileTooLargeError,
    InvalidStorageKeyError,
)

CHUNK_SIZE = 64 * 1024
SPOOL_MEMORY_LIMIT = 1024 * 1024
_KEY_PATTERN = re.compile(r"(?:[a-z0-9][a-z0-9_-]*/)*[a-z0-9][a-z0-9_-]*\.[a-z0-9]+")
_WINDOWS_RESERVED = {"con", "prn", "aux", "nul"} | {
    f"{device}{number}" for device in ("com", "lpt") for number in range(1, 10)
}


@dataclass(frozen=True, slots=True)
class StoredObject:
    key: str
    size_bytes: int
    content_type: str
    sha256: str


class StorageProvider(Protocol):
    def put(
        self, key: str, source: BinaryIO, *, content_type: str, max_bytes: int,
    ) -> StoredObject: ...

    def open(self, key: str) -> BinaryIO: ...

    def delete(self, key: str) -> None: ...

    def exists(self, key: str) -> bool: ...


def validate_key(key: str) -> tuple[str, ...]:
    """Проверяет серверный ключ, одинаково для файловой системы и S3."""
    if len(key) > 200 or _KEY_PATTERN.fullmatch(key) is None:
        raise InvalidStorageKeyError("Недопустимый ключ объекта")
    parts = tuple(key.split("/"))
    if any(part.split(".")[0] in _WINDOWS_RESERVED for part in parts):
        raise InvalidStorageKeyError("Недопустимый ключ объекта")
    return parts


def copy_limited(source: BinaryIO, destination: BinaryIO, max_bytes: int) -> tuple[int, str]:
    """Читает поток с текущей позиции и хеширует записываемые байты."""
    if max_bytes <= 0:
        raise ValueError("Лимит размера должен быть положительным")
    digest = sha256()
    size = 0
    while chunk := source.read(min(CHUNK_SIZE, max_bytes - size + 1)):
        size += len(chunk)
        if size > max_bytes:
            raise FileTooLargeError("Превышен допустимый размер файла")
        destination.write(chunk)
        digest.update(chunk)
    if size == 0:
        raise EmptyFileError("Пустой файл")
    return size, digest.hexdigest()
