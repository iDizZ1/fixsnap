from tempfile import SpooledTemporaryFile

from app.integrations.storage.base import SPOOL_MEMORY_LIMIT, copy_limited
from app.integrations.storage.exceptions import EmptyFileError, FileTooLargeError
from app.modules.documents.exceptions import GenerationError


def verified_copy(storage, key, size, digest, limit):
    if size > limit:
        raise GenerationError("PDF_LIMIT")
    file = SpooledTemporaryFile(max_size=SPOOL_MEMORY_LIMIT)
    try:
        with storage.open(key) as source:
            if copy_limited(source, file, size) != (size, digest):
                raise GenerationError("KEY_CONFLICT")
        file.seek(0)
        return file
    except (EmptyFileError, FileTooLargeError):
        file.close()
        raise GenerationError("KEY_CONFLICT") from None
    except BaseException:
        file.close()
        raise
