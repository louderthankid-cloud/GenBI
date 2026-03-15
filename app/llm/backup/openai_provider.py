from openai import OpenAI
from tenacity import retry, stop_after_attempt, wait_exponential

from .base import BaseLLMProvider
from ...core.config import settings


class OpenAIProvider(BaseLLMProvider):
    def __init__(self, api_key: str, base_url: str = None):
        self.client = OpenAI(api_key=api_key, base_url=base_url)

    @retry(
        stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=2, max=10)
    )
    def generate_response(
        self,
        system_prompt: str,
        user_prompt: str,
        model: str,
        temperature: float = 0,
        json_mode: bool = False,
    ) -> str:
        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ]

        response_format = {"type": "json_object"} if json_mode else None

        if json_mode:
            messages[0]["content"] += " Respond in JSON."

        response = self.client.chat.completions.create(
            model=model,
            messages=messages,
            temperature=temperature,
            response_format=response_format,
        )
        return response.choices[0].message.content
