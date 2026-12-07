from hashlib import sha256
from io import BytesIO

import pytest
from PIL import Image

from app.integrations.storage.exceptions import FileTooLargeError, InvalidImageError
from app.integrations.storage.images import prepare_image
from tests.storage.helpers import NonSeekable, image_bytes


@pytest.mark.parametrize(("format", "content_type", "extension"), [
    ("JPEG", "image/jpeg", "jpg"), ("PNG", "image/png", "png"), ("WEBP", "image/webp", "webp"),
])
def test_original_is_stored_byte_for_byte(settings, local, format, content_type, extension):
    original = image_bytes(format)
    source = NonSeekable(original)
    key = f"images/1a2b3c.{extension}"
    with prepare_image(source, settings, declared_content_type=content_type) as (info, prepared):
        assert info.content_type == content_type
        assert info.extension == extension
        assert (info.width, info.height) == (16, 8)
        assert info.size_bytes == len(original)
        stored = local.put(key, prepared, content_type=info.content_type, max_bytes=len(original))
        assert info.sha256 == stored.sha256 == sha256(original).hexdigest()
    assert prepared.closed
    assert not source.closed
    with local.open(key) as stream:
        assert stream.read() == original


@pytest.mark.parametrize("payload", [
    b"", b"not an image", image_bytes("GIF"), image_bytes("PNG")[:-30],
    image_bytes("JPEG")[:-25], image_bytes("WEBP")[:-3],
])
def test_reject_invalid_images(settings, payload):
    with pytest.raises(InvalidImageError), prepare_image(BytesIO(payload), settings):
        pytest.fail("Недопустимый файл прошёл проверку")


@pytest.mark.parametrize("declared_type", ["image/png", "application/octet-stream"])
def test_mime_must_match(settings, declared_type):
    with pytest.raises(InvalidImageError), prepare_image(
        BytesIO(image_bytes("JPEG")), settings, declared_content_type=declared_type,
    ):
        pytest.fail("Некорректный MIME-тип прошёл проверку")


def test_reject_animation(settings):
    with Image.new("RGB", (16, 8), "blue") as frame:
        animated = image_bytes("PNG", save_all=True, append_images=[frame], duration=100, loop=0)
    with pytest.raises(InvalidImageError), prepare_image(BytesIO(animated), settings):
        pytest.fail("Анимация прошла проверку")


@pytest.mark.parametrize("max_setting", ["image_max_width", "image_max_height", "image_max_pixels"])
def test_reject_oversized_dimensions(settings, max_setting):
    limits = settings.model_copy(update={max_setting: 7})
    with pytest.raises(InvalidImageError), prepare_image(BytesIO(image_bytes("PNG")), limits):
        pytest.fail("Изображение превысило предел размеров")


def test_reject_decompression_warning(settings, monkeypatch):
    payload = image_bytes("PNG")
    monkeypatch.setattr(Image, "MAX_IMAGE_PIXELS", 100)
    with pytest.raises(InvalidImageError), prepare_image(BytesIO(payload), settings):
        pytest.fail("Изображение с предупреждением Pillow прошло проверку")


def test_image_input_byte_limit(settings):
    payload = image_bytes("PNG")
    accepted = settings.model_copy(update={"image_max_bytes": len(payload)})
    with prepare_image(BytesIO(payload), accepted) as (info, _):
        assert info.size_bytes == len(payload)
    rejected = settings.model_copy(update={"image_max_bytes": len(payload) - 1})
    with pytest.raises(FileTooLargeError), prepare_image(BytesIO(payload), rejected):
        pytest.fail("Изображение превысило лимит объёма")
