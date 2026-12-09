import warnings
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from tempfile import SpooledTemporaryFile
from threading import Lock
from typing import BinaryIO

from PIL import Image, UnidentifiedImageError

from app.integrations.storage.base import SPOOL_MEMORY_LIMIT, copy_limited
from app.integrations.storage.config import StorageSettings
from app.integrations.storage.exceptions import EmptyFileError, InvalidImageError

_FORMATS = {
    "JPEG": ("image/jpeg", "jpg"),
    "PNG": ("image/png", "png"),
    "WEBP": ("image/webp", "webp"),
}
_WARNING_LOCK = Lock()


@dataclass(frozen=True, slots=True)
class ImageInfo:
    content_type: str
    extension: str
    width: int
    height: int
    size_bytes: int
    sha256: str


def _validate_image(
    source: BinaryIO, settings: StorageSettings, declared_content_type: str | None,
) -> tuple[str, str, int, int]:
    try:
        # В Python 3.12 фильтры предупреждений общие для потоков.
        with _WARNING_LOCK, warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            with Image.open(source, formats=list(_FORMATS)) as image:
                content_type, extension = _FORMATS[image.format]
                width, height = image.size
                if (
                    not 0 < width <= settings.image_max_width
                    or not 0 < height <= settings.image_max_height
                    or width * height > settings.image_max_pixels
                ):
                    raise InvalidImageError("Превышены допустимые размеры изображения")
                if getattr(image, "is_animated", False) or (
                    image.format == "PNG" and "loop" in image.info
                ):
                    raise InvalidImageError("Поддерживаются только статические изображения")
                if declared_content_type is not None and (
                    declared_content_type.strip().lower() != content_type
                ):
                    raise InvalidImageError("Заявленный тип изображения не совпадает с форматом")
                image.verify()
            source.seek(0)
            with Image.open(source, formats=list(_FORMATS)) as image:
                image.load()
        return content_type, extension, width, height
    except (Image.DecompressionBombError, Image.DecompressionBombWarning):
        raise InvalidImageError("Изображение слишком велико для декодирования") from None
    except (UnidentifiedImageError, OSError, SyntaxError, EOFError, ValueError):
        raise InvalidImageError("Формат изображения не поддерживается или файл повреждён") from None


@contextmanager
def prepare_image(
    source: BinaryIO, settings: StorageSettings, *, declared_content_type: str | None = None,
) -> Iterator[tuple[ImageInfo, BinaryIO]]:
    """Проверяет оригинал и выдаёт временный поток, закрываемый при выходе."""
    with SpooledTemporaryFile(max_size=SPOOL_MEMORY_LIMIT, mode="w+b") as prepared:
        try:
            size, digest = copy_limited(source, prepared, settings.image_max_bytes)
        except EmptyFileError:
            raise InvalidImageError("Пустое изображение") from None
        prepared.seek(0)
        content_type, extension, width, height = _validate_image(
            prepared, settings, declared_content_type,
        )
        prepared.seek(0)
        yield ImageInfo(content_type, extension, width, height, size, digest), prepared
