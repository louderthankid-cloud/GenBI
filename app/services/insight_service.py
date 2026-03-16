import pandas as pd
import json
from typing import Dict, Any, Optional

from app.services.llm_client import submit_prompt


async def generate_insight(
    df: pd.DataFrame,
    user_question: str,
    semantic_schema: Optional[Dict[str, Any]] = None,
) -> str:
    """
    Генерирует текстовый аналитический инсайт на основе данных SQL-запроса.

    INPUTS:
      - df: DataFrame с результатами SQL запроса.
      - user_question: Исходный вопрос пользователя.
      - semantic_schema: JSON-схема (описание колонок) из Registry.
    OUTPUTS:
      - str: Текстовый ответ.
    """
    if df.empty:
        return "нет данных по запросу"

    # контекст
    data_context = _prepare_data_context(df)

    # Форматирование схемы
    schema_context = ""
    if semantic_schema:
        # Превращаем JSON в читаемый текст: "col_name (Business Name): Description"
        schema_lines = []
        # Проверяем структуру, иногда schema это dict с ключом 'columns'
        columns_schema = semantic_schema.get("columns", semantic_schema)

        if isinstance(columns_schema, dict):
            for col, details in columns_schema.items():
                if isinstance(details, dict):
                    name = details.get("semantic_name", col)
                    desc = details.get("description", "")
                    schema_lines.append(f"- {col} ('{name}'): {desc}")
                else:
                    schema_lines.append(f"- {col}: {details}")
        schema_context = "\n".join(schema_lines)

    # ллм
    try:
        insight_text = await submit_prompt(
            template_name="data_insight",
            context_vars={
                "question": user_question,
                "schema_context": schema_context,
                "data_result": data_context,
            },
            task_name="insight",
            json_mode=False,
        )
        print(f"--- [DEBUG] Insight generated successfully: {insight_text[:50]}... ---")
        return insight_text
    except Exception as e:
        print(f"Error generating insight: {e}")
        return "Не удалось сформировать аналитический инсайт из-за ошибки сервиса."


def _prepare_data_context(df: pd.DataFrame) -> str:
    """
    Определяет стратегию сокращения данных для промпта.
    """
    row_count = len(df)

    if row_count <= 50:
        return f"Full Data ({row_count} rows):\n" + df.to_csv(index=False)

    # если много строк, но нужно как-то лучше делать выжимку, что-то с трендами и прочим, но также нужна универсальность, хз
    else:
        # Статистика
        desc = df.describe().to_string()

        head = df.head(5).to_csv(index=False)
        tail = df.tail(5).to_csv(index=False, header=False)

        return (
            f"Data Summary ({row_count} rows total):\n"
            f"Statistics:\n{desc}\n\n"
            f"First 5 rows:\n{head}\n"
            f"...\n"
            f"Last 5 rows:\n{tail}"
        )
