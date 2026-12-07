from io import BytesIO

from PIL import Image

KEY = "images/1a2b3c.jpg"
CONTENT_TYPE = "image/jpeg"
PAYLOAD = b"fixsnap-object"


class NonSeekable(BytesIO):
    def seekable(self):
        return False

    def seek(self, offset, whence=0):
        raise OSError("Поток не поддерживает seek")


def image_bytes(format: str, *, size: tuple[int, int] = (16, 8), **kwargs) -> bytes:
    with Image.new("RGB", size, "red") as image, BytesIO() as output:
        image.save(output, format, **kwargs)
        return output.getvalue()
