import errno
import logging
import os
import stat
from collections.abc import Iterator
from contextlib import ExitStack, contextmanager
from pathlib import Path
from typing import BinaryIO
from uuid import uuid4

from app.integrations.storage.base import StoredObject, copy_limited, validate_key
from app.integrations.storage.exceptions import (
    StorageAccessError,
    StorageObjectAlreadyExistsError,
    StorageObjectNotFoundError,
    StorageUnavailableError,
)

_logger = logging.getLogger(__name__)

_BINARY = getattr(os, "O_BINARY", 0)
_NOFOLLOW = getattr(os, "O_NOFOLLOW", 0)
_REPARSE_POINT = getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0)


def _require_type(info: os.stat_result, *, directory: bool) -> None:
    is_expected_type = stat.S_ISDIR(info.st_mode) if directory else stat.S_ISREG(info.st_mode)
    if not is_expected_type or getattr(info, "st_file_attributes", 0) & _REPARSE_POINT:
        raise StorageAccessError("Недопустимый путь в хранилище")


def _storage_error(error: OSError) -> StorageAccessError | StorageUnavailableError:
    if isinstance(error, (PermissionError, NotADirectoryError, IsADirectoryError)):
        return StorageAccessError("Нет доступа к локальному хранилищу")
    if error.errno == errno.ELOOP:
        return StorageAccessError("Недопустимый путь в хранилище")
    return StorageUnavailableError("Ошибка локального хранилища")


def _cleanup_temporary(temporary: Path, directory: int | None) -> None:
    """Очистка не должна менять результат публикации или скрывать исходную ошибку."""
    try:
        os.unlink(temporary, dir_fd=directory)
    except FileNotFoundError:
        pass
    except OSError:
        # Не записываем путь, исходное исключение и содержимое объекта в лог.
        _logger.warning("Не удалось удалить временный файл хранилища")


class LocalStorageProvider:
    def __init__(self, root: Path) -> None:
        self.root = Path(os.path.abspath(root))

    @contextmanager
    def _parent(
        self, parts: tuple[str, ...], *, create: bool = False,
    ) -> Iterator[tuple[int | None, Path]]:
        segments = (*self.root.parts[1:], *parts[:-1])
        path = Path(self.root.anchor)

        if os.name == "posix":
            flags = os.O_RDONLY | os.O_DIRECTORY | _NOFOLLOW
            with ExitStack() as stack:
                directory = os.open(path, flags)
                stack.callback(os.close, directory)
                for segment in segments:
                    if create:
                        try:
                            os.mkdir(segment, mode=0o700, dir_fd=directory)
                        except FileExistsError:
                            pass
                    directory = os.open(segment, flags, dir_fd=directory)
                    stack.callback(os.close, directory)
                yield directory, Path(parts[-1])
            return

        # Windows: отклоняем reparse points. Корень и его родители защищаются ACL.
        _require_type(path.lstat(), directory=True)
        for segment in segments:
            path /= segment
            if create:
                path.mkdir(mode=0o700, exist_ok=True)
            _require_type(path.lstat(), directory=True)
        yield None, path / parts[-1]

    def put(
        self, key: str, source: BinaryIO, *, content_type: str, max_bytes: int,
    ) -> StoredObject:
        parts = validate_key(key)
        try:
            with self._parent(parts, create=True) as (directory, target):
                temporary = target.with_name(f".storage-{uuid4().hex}")
                flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | _BINARY | _NOFOLLOW
                descriptor = os.open(temporary, flags, mode=0o600, dir_fd=directory)
                try:
                    with os.fdopen(descriptor, "wb") as file:
                        size, digest = copy_limited(source, file, max_bytes)
                        file.flush()
                        os.fsync(file.fileno())
                    try:
                        os.link(temporary, target, src_dir_fd=directory, dst_dir_fd=directory)
                    except FileExistsError:
                        raise StorageObjectAlreadyExistsError("Ключ объекта уже занят") from None
                finally:
                    _cleanup_temporary(temporary, directory)
            return StoredObject(key=key, size_bytes=size, content_type=content_type, sha256=digest)
        except OSError as error:
            raise _storage_error(error) from None

    def open(self, key: str) -> BinaryIO:
        parts = validate_key(key)
        try:
            with self._parent(parts) as (directory, target):
                _require_type(os.lstat(target, dir_fd=directory), directory=False)
                flags = os.O_RDONLY | _BINARY | _NOFOLLOW | getattr(os, "O_NONBLOCK", 0)
                descriptor = os.open(target, flags, dir_fd=directory)
                try:
                    _require_type(os.fstat(descriptor), directory=False)
                    return os.fdopen(descriptor, "rb")
                except BaseException:
                    os.close(descriptor)
                    raise
        except FileNotFoundError:
            raise StorageObjectNotFoundError("Объект не найден") from None
        except OSError as error:
            raise _storage_error(error) from None

    def delete(self, key: str) -> None:
        parts = validate_key(key)
        try:
            with self._parent(parts) as (directory, target):
                _require_type(os.lstat(target, dir_fd=directory), directory=False)
                os.unlink(target, dir_fd=directory)
        except FileNotFoundError:
            return
        except OSError as error:
            raise _storage_error(error) from None

    def exists(self, key: str) -> bool:
        parts = validate_key(key)
        try:
            with self._parent(parts) as (directory, target):
                _require_type(os.lstat(target, dir_fd=directory), directory=False)
        except FileNotFoundError:
            return False
        except OSError as error:
            raise _storage_error(error) from None
        return True
