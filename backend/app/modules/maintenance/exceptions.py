from app.core.exceptions import ConflictError


class VersionConflict(ConflictError):
    code = "MAINTENANCE_VERSION_CONFLICT"
    default_message = "Заявка была изменена. Обновите данные"

    def __init__(self, version: int) -> None:
        super().__init__(details={"current_version": version})


class PhotosRequired(ConflictError):
    code = "MAINTENANCE_PHOTOS_REQUIRED"
    default_message = "Прикрепите фотографию перед выполнением команды"


class RequestQuotaExceeded(ConflictError):
    code = "MAINTENANCE_QUOTA_EXCEEDED"
    default_message = "Достигнут лимит заявок или черновиков"
