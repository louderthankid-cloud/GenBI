from typing import Type
from .base import BaseLLMProvider
from .openai_provider import OpenAIProvider
from .google_provider import GoogleProvider
from .ollama_provider import OllamaProvider
from ...core.config import settings


def get_llm_provider() -> BaseLLMProvider:
    """
    Создает провайдера на основе настроек settings.LLM_PROVIDER
    """
    provider_type = settings.LLM_PROVIDER.lower()  # 'openai' / 'ollama'

    if provider_type == "openai":
        return OpenAIProvider(api_key=settings.OPENAI_API_KEY)

    elif provider_type == "google":
        return GoogleProvider(api_key=settings.GEMINI_API_KEY)

    elif provider_type == "ollama":
        return OllamaProvider(base_url=settings.OLLAMA_BASE_URL)

    else:
        raise ValueError(f"Unknown LLM Provider: {provider_type}")
