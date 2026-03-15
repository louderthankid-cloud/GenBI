from pydantic import BaseModel
from typing import List, Dict, Any, Optional
from uuid import UUID
from datetime import datetime


# входные данные
class DashboardCreate(BaseModel):
    title: str
    description: Optional[str] = None


class WidgetCreate(BaseModel):
    # Данные от /analytics/ask
    title: str
    sql_query: str
    chart_type: str
    chart_config: Dict[str, Any]
    insight_text: Optional[str] = None

    # Сами данные для сохранения в первый снапшот
    data: List[Dict[str, Any]]


# выходные данные


class WidgetSnapshotResponse(BaseModel):
    data: List[Dict[str, Any]]
    created_at: datetime


class WidgetResponse(BaseModel):
    id: UUID
    title: str
    chart_type: str
    chart_config: Dict[str, Any]
    insight_text: Optional[str]
    layout_config: Optional[Dict[str, Any]]
    # Возвращаем последний снапшот сразу
    last_snapshot: Optional[WidgetSnapshotResponse] = None


# упрощённая
class DashboardSummary(BaseModel):
    id: UUID
    title: str
    description: Optional[str]
    created_at: datetime


class DashboardResponse(BaseModel):
    id: UUID
    title: str
    description: Optional[str]
    widgets: List[WidgetResponse] = []
    created_at: datetime
