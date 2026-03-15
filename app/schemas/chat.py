from pydantic import BaseModel
from typing import List, Dict, Any, Optional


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
    data: List[Dict[str, Any]]  # результат выборки
    chart_config: Optional[Dict[str, Any]] = None  # JSON для чарта
    insight: Optional[str] = None  # краткий текстовый вывод
    error: Optional[str] = None
