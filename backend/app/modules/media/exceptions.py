from app.core.exceptions import AppError, ConflictError


class UploadInProgressError(ConflictError):
    code = "MEDIA_UPLOAD_IN_PROGRESS"
    default_message = "Загрузка ещё выполняется"


class UploadConflictError(ConflictError):
    code = "MEDIA_UPLOAD_CONFLICT"
    default_message = "Этот идентификатор загрузки уже использован"


class MediaQuotaError(ConflictError):
    code = "MEDIA_QUOTA_EXCEEDED"
    default_message = "Достигнут лимит фотографий или загрузок"


class TargetHasPhotosError(ConflictError):
    code = "MEDIA_TARGET_HAS_PHOTOS"
    default_message = "Сначала удалите фотографии"


class MediaFileTooLargeError(AppError):
    status_code = 413
    code = "MEDIA_FILE_TOO_LARGE"
    default_message = "Превышен допустимый размер файла или запроса"


class UnsupportedMediaError(AppError):
    status_code = 415
    code = "MEDIA_UNSUPPORTED_TYPE"
    default_message = "Тип содержимого не поддерживается"
