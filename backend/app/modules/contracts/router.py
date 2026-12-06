from fastapi import APIRouter

router = APIRouter(prefix="/contracts", tags=["contracts"])

# Добавляйте маршруты только после реализации сервиса и проверки прав доступа.
