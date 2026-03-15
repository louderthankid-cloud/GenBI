import requests
import json
import logging
from tenacity import retry, stop_after_attempt, wait_exponential

from .base import BaseLLMProvider
from ...core.config import settings

logger = logging.getLogger(__name__)


class OllamaProvider(BaseLLMProvider):
    def __init__(self, base_url: str):
        self.base_url = base_url.replace("/v1", "")
        self.api_url = f"{self.base_url}/api/chat"

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=2, max=10),
        reraise=True,
    )
    def generate_response(
        self,
        system_prompt: str,
        user_prompt: str,
        model: str,
        temperature: float = 0.0,
        json_mode: bool = False,
    ) -> str:

        payload = {
            "model": model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "stream": False,
            "options": {
                "temperature": temperature,
                # "num_ctx": 4096 # пока хз
            },
        }

        # JSON режим для оллама
        if json_mode:
            payload["format"] = "json"

        try:
            response = requests.post(
                self.api_url, json=payload, timeout=settings.LLM_TIMEOUT
            )
            response.raise_for_status()

            result = response.json()
            content = result.get("message", {}).get("content", "")

            return content

        except requests.exceptions.RequestException as e:
            logger.error(f"Ollama API Connection Error: {e}")
            raise
