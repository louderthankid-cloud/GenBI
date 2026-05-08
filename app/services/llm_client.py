import time
import langchain
from tenacity import retry, stop_after_attempt, wait_exponential
import json
from fastapi.concurrency import run_in_threadpool

from langchain_core.messages import SystemMessage, HumanMessage
from langchain.agents import create_agent
from langchain_core.prompts import PromptTemplate
from langchain_core.callbacks import BaseCallbackHandler

from app.llm.llm_factory import get_llm
from app.services.prompt_manager import render_prompt
from app.core.llm_logger import log_llm_interaction

from ..core.config import settings
from app.core.model_config import model_router

# from ..llm.backup.factory import get_llm_provider


class AgentLogCallback(BaseCallbackHandler):
    """Слушает события агента и пишет их в консоль и файл логов"""

    def on_tool_start(self, serialized: dict, input_str: str, **kwargs):
        tool_name = serialized.get("name", "unknown_tool")
        msg = f"\n[АГЕНТ ВЫЗЫВАЕТ ИНСТРУМЕНТ]: {tool_name}\n[ПЕРЕДАННЫЕ АРГУМЕНТЫ]: {input_str}\n"
        print(msg)

    def on_tool_end(self, output: str, **kwargs):
        # Обрезаем вывод, чтобы огромный HTML не взорвал консоль
        short_out = str(output)[:1000]
        msg = f"\n[РЕЗУЛЬТАТ ИНСТРУМЕНТА]:\n{short_out}...\n"
        print(msg)

    def on_tool_error(self, error: Exception, **kwargs):
        msg = f"\n[ОШИБКА ИНСТРУМЕНТА]: {str(error)}\n"
        print(msg)


def _extract_text_from_content(content) -> str:
    """Извлекает чистый текст из ответа LLM"""
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        text_parts = []
        for item in content:
            if isinstance(item, str):
                text_parts.append(item)
            elif isinstance(item, dict) and "text" in item:
                text_parts.append(item["text"])
        return "\n".join(text_parts)
    return str(content)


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
    tools: list = None,  # нужно для агентов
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

    content = ""
    try:
        if tools:
            task_config = model_router.get_task_config(task_name)
            max_iterations = task_config.get("max_iterations", 6)

            agent = create_agent(
                model=llm,
                tools=tools,
                system_prompt=full_prompt_text,
            )

            result = await agent.ainvoke(
                {
                    "messages": [
                        (
                            "user",
                            context_vars.get(
                                "user_message",
                                user_message
                                or "begin the task based on the provided instructions",
                            ),
                        )
                    ]
                },
                config={
                    "callbacks": [AgentLogCallback()],
                    "recursion_limit": max_iterations * 2,
                },
            )

            content = result["messages"][-1].content
            content = _extract_text_from_content(content)
            return content

        else:

            # билдим сообщения
            messages = [HumanMessage(content=full_prompt_text)]
            if user_message:
                messages.append(HumanMessage(content=user_message))

            model_name = getattr(
                llm, "model_name", getattr(llm, "model", "Unknown Model")
            )
            print(f"--- [DEBUG] Task: {task_name} | Model: {model_name} ---")
            response = await llm.ainvoke(messages)
            print("--- [DEBUG] LLM Response received ---")
            content = response.content
            content = _extract_text_from_content(content)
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
