class StorageError(Exception):
    """Безопасная ошибка инфраструктуры хранения."""


class InvalidStorageKeyError(StorageError):
    """Недопустимый ключ объекта."""


class EmptyFileError(StorageError):
    """Объект не содержит данных."""


class InvalidImageError(StorageError):
    """Изображение не прошло проверку."""


class FileTooLargeError(StorageError):
    """Поток превышает допустимый размер."""


class StorageObjectNotFoundError(StorageError):
    """Объект отсутствует."""


class StorageObjectAlreadyExistsError(StorageError):
    """Ключ объекта уже занят."""


class StorageAccessError(StorageError):
    """Операция с хранилищем запрещена."""


class StorageUnavailableError(StorageError):
    """Хранилище недоступно."""


class StorageWriteOutcomeUnknownError(StorageUnavailableError):
    """Результат попытки записи не подтверждён."""
