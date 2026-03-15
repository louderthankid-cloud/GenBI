from pydantic import BaseModel, Field
from typing import List, Optional, Literal, Dict, Any, Union


class VizSchema(BaseModel):
    """
    Универсальное описание намерения визуализации.
    """

    chart_type: Literal[
        "metric", "bar", "line", "pie", "scatter", "stat", "table", "area"
    ]
    title: str

    x_axis: Optional[str] = Field(
        default=None,
        description="Name of the column for the X axis (optional for metrics/stats)",
    )

    y_axis: Optional[Union[str, List[str]]] = Field(
        default=None, description="Name of the column(s) for the Y axis"
    )

    color_by: Optional[str] = None

    size_by: Optional[str] = None

    barmode: Literal["group", "stack", "overlay", "relative"] = "group"

    reasoning: Optional[str] = None


class VizResult(BaseModel):
    """
    Результат работы рендерера, готовый к отправке на фронт.
    """

    engine: str  # 'plotly', 'echarts', 'image'
    config: Dict[str, Any]  # Сам JSON конфиг
    error: Optional[str] = None
