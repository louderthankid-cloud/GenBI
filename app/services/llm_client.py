import time
from typing import Dict, Any, Optional
from tenacity import retry, stop_after_attempt, wait_exponential
import json
from fastapi.concurrency import run_in_threadpool
from langchain_core.messages import SystemMessage, HumanMessage

from app.llm.llm_factory import get_llm
from app.services.prompt_manager import render_prompt
from app.core.llm_logger import log_llm_interaction

from ..core.config import settings

# from ..llm.backup.factory import get_llm_provider


@retry(
    stop=stop_after_attempt(3),
    wait=wait_exponential(multiplier=1, min=2, max=10),
    reraise=True,
)
async def submit_prompt(
    template_name: str,
    context_vars: dict,
    task_name: str,
    user_message: str = None,
    json_mode: bool = False,
) -> str:
    """
    Выполняет запрос к LLM используя шаблон Jinja2.
    """
    start_time = time.time()

    # Юзаем шаблоны жинжа
    full_prompt_text = render_prompt(template_name, **context_vars)

    # print("full_prompt_text:", full_prompt_text)

    # Получаем модель
    llm = get_llm(task_name=task_name, json_mode=json_mode)

    # билдим сообщения
    messages = [HumanMessage(content=full_prompt_text)]
    if user_message:
        messages.append(HumanMessage(content=user_message))

    try:
        model_name = getattr(llm, "model_name", getattr(llm, "model", "Unknown Model"))
        print(f"--- [DEBUG] Task: {task_name} | Model: {model_name} ---")
        response = await llm.ainvoke(messages)
        print("--- [DEBUG] LLM Response received ---")
        content = response.content
        return content

    except Exception as e:
        print(f"[ERROR] вызов llm не удался: {e} ---")
        content = f"ERROR: {str(e)}"
        raise e

    finally:
        await run_in_threadpool(
            log_llm_interaction,
            full_prompt_text,
            user_message or "",
            content,
            start_time,
        )


"""
# @retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=2, max=10), reraise=True) #не нужно, так как retry уже внутри провайдера
def submit_prompt(
    system_prompt: str, user_prompt: str, json_mode: bool = False, timeout: int = 30
) -> str:
    llm = get_llm_provider()

    start_time = time.time()
    response_content = ""

    try:
        response_content = llm.generate_response(
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            model=settings.LLM_MODEL,
            temperature=0.0,
            json_mode=json_mode,
        )
        return response_content

    except Exception as e:
        response_content = f"ERROR: {str(e)}"
        raise e

    finally:
        log_llm_interaction(system_prompt, user_prompt, response_content, start_time)
"""
