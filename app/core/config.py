from pydantic_settings import BaseSettings
from typing import Optional


class Settings(BaseSettings):
    """
    Централизованное хранение конфигурации через переменные окружения (.env).
    python -m app.main
    """

    OPENAI_API_KEY: Optional[str] = None
    GEMINI_API_KEY: Optional[str] = None
    OPENROUTER_API_KEY: Optional[str] = None
    GIGACHAT_CREDENTIALS: Optional[str] = None
    OLLAMA_BASE_URL: str = "http://localhost:11434"

    DATABASE_URL: str
    ASYNC_DATABASE_URL: str
    SYNC_DATABASE_URL: str  # для пандас

    SECRET_KEY: str = "sec"
    DEBUG_MODE: bool = True

    # LLM_MODEL: str = "GigaChat:latest"  # "qwen2.5-coder:3b" GigaChat:latest
    # LLM_PROVIDER: str = (
    #    "gigachat"  # "ollama"  # или "ollama" "google" "openai" "gigachat"
    # )
    LLM_TIMEOUT: int = 600

    POSTGRES_POOL_SIZE: int = 20
    POSTGRES_MAX_OVERFLOW: int = 20

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
        extra = "ignore"


settings = Settings()
