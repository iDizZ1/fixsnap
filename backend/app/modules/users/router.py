from fastapi import APIRouter

router = APIRouter(prefix="/users", tags=["users"])

# Добавляйте маршруты только после реализации сервиса и проверки прав доступа.
