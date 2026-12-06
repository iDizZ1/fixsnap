from fastapi import APIRouter

router = APIRouter(prefix="/contracts/{contract_id}/inventory", tags=["inventory"])

# Добавляйте маршруты только после реализации сервиса и проверки прав доступа.
