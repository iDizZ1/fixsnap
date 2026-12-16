from app.core.exceptions import ConflictError


class VersionConflict(ConflictError):
    code = "INSPECTION_VERSION_CONFLICT"

    def __init__(self, version):
        super().__init__("Обновите осмотр", details={"current_version": version})


class AlreadyOpen(ConflictError):
    code = "INSPECTION_ALREADY_OPEN"
    default_message = "В договоре уже есть открытый осмотр"


class TaskFilled(ConflictError):
    code = "INSPECTION_TASK_FILLED"
    default_message = "Кадр уже загружен"


class NotReady(ConflictError):
    code = "INSPECTION_NOT_READY"
    default_message = "Набор кадров или оценок неполон"


class Quota(ConflictError):
    code = "INSPECTION_QUOTA_EXCEEDED"
    default_message = "Достигнут лимит осмотра"
