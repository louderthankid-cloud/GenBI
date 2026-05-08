from pydantic import BaseModel, Field
from typing import Literal, Any


class VizSchema(BaseModel):
    """
    Универсальное описание визуализации
    """

    chart_type: Literal[
        "metric", "bar", "line", "pie", "scatter", "stat", "table", "area"
    ]
    title: str

    x_axis: str | None = Field(
        default=None,
        description="Name of the column for the X axis (optional for metrics/stats)",
    )

    y_axis: str | list[str] | None = Field(
        default=None, description="Name of the column(s) for the Y axis"
    )

    color_by: str | None

    size_by: str | None

    barmode: Literal["group", "stack", "overlay", "relative"] = "group"

    reasoning: str | None


class VizResult(BaseModel):
    """
    Результат работы рендерера
    """

    engine: str  # 'plotly', 'echarts', 'image'
    config: dict[str, Any]  # Сам JSON конфиг
    error: str | None
