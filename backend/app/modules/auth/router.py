from fastapi import APIRouter

router = APIRouter(prefix="/auth", tags=["auth"])

# Добавляйте маршруты только после реализации сервиса и проверки прав доступа.
