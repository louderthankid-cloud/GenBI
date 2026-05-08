from pydantic import BaseModel
from typing import Any
from uuid import UUID
from datetime import datetime


# входные данные
class DashboardCreate(BaseModel):
    title: str
    description: str | None


class WidgetCreate(BaseModel):
    # Данные от /analytics/ask
    title: str
    sql_query: str
    chart_type: str
    chart_config: dict[str, Any]
    insight_text: str | None

    # Сами данные для сохранения в первый снапшот
    data: list[dict[str, Any]]


# выходные данные


class WidgetSnapshotResponse(BaseModel):
    data: list[dict[str, Any]]
    created_at: datetime


class WidgetResponse(BaseModel):
    id: UUID
    title: str
    chart_type: str
    chart_config: dict[str, Any]
    insight_text: str | None
    layout_config: dict[str, Any] | None
    # Возвращаем последний снапшот сразу
    last_snapshot: WidgetSnapshotResponse | None


# упрощённая
class DashboardSummary(BaseModel):
    id: UUID
    title: str
    description: str | None
    created_at: datetime


class DashboardResponse(BaseModel):
    id: UUID
    title: str
    description: str | None
    widgets: list[WidgetResponse] = []
    created_at: datetime
