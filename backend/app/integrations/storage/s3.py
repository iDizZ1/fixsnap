import io
from base64 import b64encode
from tempfile import SpooledTemporaryFile
from typing import BinaryIO, cast

from botocore.client import BaseClient
from botocore.exceptions import (
    BotoCoreError,
    ClientError,
    CredentialRetrievalError,
    HTTPClientError,
    NoCredentialsError,
    ParamValidationError,
    PartialCredentialsError,
    UnknownParameterError,
)
from botocore.exceptions import (
    ConnectionError as SDKConnectionError,
)
from botocore.response import StreamingBody

from app.integrations.storage.base import (
    SPOOL_MEMORY_LIMIT,
    StoredObject,
    copy_limited,
    validate_key,
)
from app.integrations.storage.exceptions import (
    StorageAccessError,
    StorageObjectAlreadyExistsError,
    StorageObjectNotFoundError,
    StorageUnavailableError,
    StorageWriteOutcomeUnknownError,
)


class _S3ReadStream(io.RawIOBase):
    def __init__(self, body: StreamingBody) -> None:
        super().__init__()
        self._body = body

    def readable(self) -> bool:
        return True

    def read(self, size: int = -1) -> bytes:
        if self.closed:
            raise ValueError("Поток уже закрыт")
        try:
            return self._body.read(None if size < 0 else size)
        except (BotoCoreError, OSError):
            raise StorageUnavailableError("Ошибка чтения из S3") from None

    def readinto(self, buffer) -> int:
        chunk = self.read(len(buffer))
        buffer[:len(chunk)] = chunk
        return len(chunk)

    def close(self) -> None:
        if not self.closed:
            try:
                self._body.close()
            finally:
                super().close()


class S3StorageProvider:
    def __init__(self, bucket: str, client: BaseClient) -> None:
        self._bucket = bucket
        self._client = client

    def _call(self, operation: str, **params):
        try:
            return getattr(self._client, operation)(Bucket=self._bucket, **params)
        except ClientError as error:
            response = error.response
            code = response.get("Error", {}).get("Code")
            status = response.get("ResponseMetadata", {}).get("HTTPStatusCode")
            if status in {401, 403} or code in {"AccessDenied", "InvalidAccessKeyId"}:
                raise StorageAccessError("Нет доступа к хранилищу S3") from None
            if operation == "put_object":
                if status == 409 or code == "ConditionalRequestConflict":
                    # Конкурентный конфликт не подтверждает наличие объекта по ключу.
                    raise StorageWriteOutcomeUnknownError(
                        "Конфликт условной записи в S3, проверьте состояние объекта",
                    ) from None
                if status == 412 or code == "PreconditionFailed":
                    raise StorageObjectAlreadyExistsError("Ключ объекта уже занят") from None
                if status in {408, 429} or (status is not None and status >= 500) or code in {
                    "RequestTimeout", "RequestTimeoutException", "SlowDown",
                }:
                    raise StorageWriteOutcomeUnknownError(
                        "Результат записи в S3 неизвестен",
                    ) from None
            if operation in {"get_object", "head_object", "delete_object"}:
                if code == "NoSuchKey":
                    raise StorageObjectNotFoundError("Объект не найден") from None
                if status == 404 and code != "NoSuchBucket":
                    # HEAD может вернуть только статус, одинаковый для двух видов отсутствия.
                    self._call("head_bucket")
                    raise StorageObjectNotFoundError("Объект не найден") from None
            raise StorageUnavailableError("Операция с хранилищем S3 не выполнена") from None
        except (NoCredentialsError, PartialCredentialsError, CredentialRetrievalError):
            raise StorageAccessError("Учётные данные хранилища недоступны") from None
        except (ParamValidationError, UnknownParameterError):
            # Ошибка проверки параметров возникает до отправки запроса.
            raise StorageUnavailableError("Недопустимые параметры запроса к S3") from None
        except (SDKConnectionError, HTTPClientError):
            if operation == "put_object":
                raise StorageWriteOutcomeUnknownError("Результат записи в S3 неизвестен") from None
            raise StorageUnavailableError("Не удалось подключиться к S3") from None
        except BotoCoreError:
            # Неизвестный сбой SDK мог возникнуть уже после отправки записи.
            if operation == "put_object":
                raise StorageWriteOutcomeUnknownError("Результат записи в S3 неизвестен") from None
            raise StorageUnavailableError("Ошибка клиента хранилища S3") from None

    def put(
        self, key: str, source: BinaryIO, *, content_type: str, max_bytes: int,
    ) -> StoredObject:
        validate_key(key)
        with SpooledTemporaryFile(max_size=SPOOL_MEMORY_LIMIT, mode="w+b") as prepared:
            size, digest = copy_limited(source, prepared, max_bytes)
            prepared.seek(0)
            self._call(
                "put_object", Key=key, Body=prepared, ContentLength=size, ContentType=content_type,
                IfNoneMatch="*", ChecksumSHA256=b64encode(bytes.fromhex(digest)).decode("ascii"),
            )
        return StoredObject(key=key, size_bytes=size, content_type=content_type, sha256=digest)

    def open(self, key: str) -> BinaryIO:
        validate_key(key)
        return cast(BinaryIO, _S3ReadStream(self._call("get_object", Key=key)["Body"]))

    def delete(self, key: str) -> None:
        validate_key(key)
        try:
            self._call("delete_object", Key=key)
        except StorageObjectNotFoundError:
            pass

    def exists(self, key: str) -> bool:
        validate_key(key)
        try:
            self._call("head_object", Key=key)
        except StorageObjectNotFoundError:
            return False
        return True
