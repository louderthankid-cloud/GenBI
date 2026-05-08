from pydantic import BaseModel
from typing import Any


class QuestionRequest(BaseModel):
    """
    Модель входящего вопроса.
    """

    question: str
    include_data: bool = True
    include_chart: bool = True
    include_insight: bool = True


class QuestionResponse(BaseModel):
    """
    Модель ответа на аналитический вопрос.
    """

    sql_query: str  # сгенерированный SQL
    data: list[dict[str, Any]]  # результат выборки
    chart_config: dict[str, Any] | None  # JSON для чарта
    insight: str | None  # краткий текстовый вывод
    error: str | None
