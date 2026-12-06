from fastapi import APIRouter

router = APIRouter(tags=["invitations"])

# Планируется: POST /contracts/{contract_id}/invitations
# Планируется: POST /invitations/accept
# Не добавляйте публичные маршруты до реализации проверки прав и сервисов.
