from fastapi import APIRouter
from app.core.config import get_settings

router = APIRouter()

@router.get("/health")
def health() -> dict[str, str]:
    settings = get_settings()
    return {"name": "SaysAI", "version": "0.2.0", "status": "operational", "environment": settings.app_env}
