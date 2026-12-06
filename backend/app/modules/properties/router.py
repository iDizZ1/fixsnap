from fastapi import APIRouter

router = APIRouter(prefix="/properties", tags=["properties"])

# Добавляйте маршруты только после реализации сервиса и проверки прав доступа.
