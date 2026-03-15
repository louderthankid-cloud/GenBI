import logging
from tenacity import retry, stop_after_attempt, wait_exponential
from typing import Optional

from google import genai
from google.genai import types

from .backup.base import BaseLLMProvider

logger = logging.getLogger(__name__)


class GoogleProvider(BaseLLMProvider):
    def __init__(
        self,
        api_key: str,
        vertexai: bool = False,
        project: Optional[str] = None,
        location: Optional[str] = None,
    ):
        client_kwargs = {"api_key": api_key}
        if vertexai:
            client_kwargs.update(
                {"vertexai": True, "project": project, "location": location}
            )
        self.client = genai.Client(
            **{k: v for k, v in client_kwargs.items() if v is not None}
        )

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

        system_text = system_prompt
        if json_mode:
            system_text += "\nOutput valid JSON only, no additional text."

        system_content = types.Content(
            role="system", parts=[types.Part.from_text(text=system_text)]
        )
        user_content = types.Content(
            role="user", parts=[types.Part.from_text(text=user_prompt)]
        )

        config = types.GenerateContentConfig(temperature=temperature)

        # Вызов API
        try:
            response = self.client.models.generate_content(
                model=model, contents=[system_content, user_content], config=config
            )
        except Exception as e:
            logger.exception("Google GenAI generate_content error")
            raise

        return (response.text or "").strip()
