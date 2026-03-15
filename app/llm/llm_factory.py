from langchain_openai import ChatOpenAI
from langchain_ollama import ChatOllama
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_gigachat.chat_models import GigaChat

from app.core.config import settings
from app.core.model_config import model_router


def get_llm(task_name: str = "default", json_mode: bool = False):
    """
    Возвращает LangChain Chat Model (BaseChatModel). замена функции base provider
    """

    config = model_router.get_task_config(task_name)

    print(f"\n[DEBUG FACTORY] Task requested: '{task_name}'")
    print(f"[DEBUG FACTORY] Full Config loaded for task: {config}")

    provider = config.get("provider", "ollama").lower()
    print(f"[DEBUG FACTORY] DETERMINED PROVIDER: {provider}")

    model_name = config.get("model", "qwen2.5-coder:7b")
    temperature = config.get("temperature", 0.0)
    timeout = settings.LLM_TIMEOUT

    # Общие параметры
    kwargs = {
        "temperature": temperature,
        "model": model_name,
        "request_timeout": timeout,
    }

    # Настройка json режима, если есть у провайдера
    model_kwargs = {}
    if json_mode:
        model_kwargs["response_format"] = {"type": "json_object"}

    # provider = settings.LLM_PROVIDER.lower()

    if provider == "openai":
        return ChatOpenAI(
            openai_api_key=settings.OPENAI_API_KEY, model_kwargs=model_kwargs, **kwargs
        )

    elif provider == "openrouter":
        return ChatOpenAI(
            base_url="https://openrouter.ai/api/v1",
            openai_api_key=settings.OPENROUTER_API_KEY,
            model_kwargs=model_kwargs,
            **kwargs,
        )

    elif provider == "ollama":
        return ChatOllama(
            base_url=settings.OLLAMA_BASE_URL,
            format="json" if json_mode else "",
            **kwargs,
        )

    elif provider == "google":
        return ChatGoogleGenerativeAI(
            google_api_key=settings.GEMINI_API_KEY,
            **kwargs,
        )

    elif provider == "gigachat":
        return GigaChat(
            credentials=settings.GIGACHAT_CREDENTIALS,
            # verify_ssl_certs=settings.GIGACHAT_VERIFY_SSL,
            model=kwargs.get("model", "GigaChat:latest"),
            temperature=kwargs.get("temperature", 0.0),
            timeout=kwargs.get("request_timeout", settings.LLM_TIMEOUT),
            verify_ssl_certs=False,
        )

    else:
        raise ValueError(f"Unknown provider: {provider}")
