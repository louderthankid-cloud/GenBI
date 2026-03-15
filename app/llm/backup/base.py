from abc import ABC, abstractmethod
from typing import Optional, Dict, Any


class BaseLLMProvider(ABC):
    """
    Абстрактный класс для любого LLM провайдера. на langchain заменю
    """

    @abstractmethod
    def generate_response(
        self,
        system_prompt: str,
        user_prompt: str,
        model: str,
        temperature: float = 0.0,
        json_mode: bool = False,
    ) -> str:
        """
        Единый метод генерации текста.
        INPUTS: промпты, модель, настройки.
        OUTPUTS: чистый текст ответа (str).
        """
        pass
