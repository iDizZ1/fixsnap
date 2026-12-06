from fastapi import APIRouter

router = APIRouter(tags=["health"])


@router.get("/health")
def health() -> dict[str, str]:
    """Проверка работы API независимо от состояния базы данных."""
    return {"status": "ok"}
