from fastapi import APIRouter
from app.core.config import get_settings
from app.services.groq_provider import ProviderFailure, list_available_models

router = APIRouter()

@router.get("/health")
def health() -> dict[str, str]:
    settings = get_settings()
    return {"name": "SaysAI", "version": "0.2.0", "status": "operational", "environment": settings.app_env}


@router.get("/health/providers")
def provider_readiness() -> dict[str, object]:
    settings = get_settings()
    result: dict[str, object] = {
        "provider": "groq",
        "credentials_configured": bool(settings.groq_api_key.strip()),
        "chat_model": settings.groq_chat_model,
        "transcription_model": settings.groq_stt_model,
        "chat_model_available": False,
        "transcription_model_available": False,
        "status": "not_configured",
    }
    if not settings.groq_api_key.strip():
        return result
    try:
        available = list_available_models()
        result.update(
            chat_model_available=settings.groq_chat_model in available,
            transcription_model_available=settings.groq_stt_model in available,
        )
        result["status"] = "ready" if result["chat_model_available"] and result["transcription_model_available"] else "model_unavailable"
    except ProviderFailure as exc:
        result.update(status=exc.code, message=exc.message)
    return result
