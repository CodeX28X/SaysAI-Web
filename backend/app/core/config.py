from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=BACKEND_ROOT / ".env", env_file_encoding="utf-8", extra="ignore")
    app_env: str = "development"
    app_host: str = "127.0.0.1"
    app_port: int = 8000
    database_url: str = f"sqlite:///{(BACKEND_ROOT / 'data' / 'saysai.db').as_posix()}"
    demo_session_secret: str = "local-only-demo-cookie-secret-change-before-deployment"
    groq_api_key: str = ""
    groq_chat_model: str = "openai/gpt-oss-120b"
    groq_stt_model: str = "whisper-large-v3-turbo"
    groq_timeout_seconds: float = 20.0
    audio_storage_dir: str = str(BACKEND_ROOT / "storage" / "recordings")
    max_audio_upload_bytes: int = 15_000_000
    max_recording_seconds: int = 180


@lru_cache
def get_settings() -> Settings:
    return Settings()
