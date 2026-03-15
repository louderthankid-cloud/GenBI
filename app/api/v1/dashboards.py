from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import Engine, text
from typing import List
import json
import pandas as pd
import numpy as np

from ...api.dependencies import get_db_engine
from ...schemas.dashboard import (
    DashboardCreate,
    DashboardResponse,
    DashboardSummary,
    WidgetCreate,
    WidgetResponse,
)

router = APIRouter()


@router.get("/", response_model=List[DashboardSummary])
def list_dashboards(engine: Engine = Depends(get_db_engine)):
    """список всех дашбордов"""
    with engine.connect() as conn:
        result = (
            conn.execute(
                text(
                    "SELECT id, title, description, created_at FROM dashboards ORDER BY created_at DESC"
                )
            )
            .mappings()
            .all()
        )
    return result


# создание борда
@router.post("/", response_model=DashboardResponse)
def create_dashboard(dash: DashboardCreate, engine: Engine = Depends(get_db_engine)):
    with engine.begin() as conn:
        result = (
            conn.execute(
                text(
                    "INSERT INTO dashboards (title, description) VALUES (:title, :desc) RETURNING id, created_at"
                ),
                {"title": dash.title, "desc": dash.description},
            )
            .mappings()
            .fetchone()
        )

    return {
        "id": result["id"],
        "title": dash.title,
        "description": dash.description,
        "created_at": result["created_at"],
        "widgets": [],
    }


# получение дашборда
@router.get("/{dashboard_id}", response_model=DashboardResponse)
def get_dashboard(dashboard_id: str, engine: Engine = Depends(get_db_engine)):
    with engine.connect() as conn:
        # Получаем сам дашборд
        dash = (
            conn.execute(
                text("SELECT * FROM dashboards WHERE id = :id"), {"id": dashboard_id}
            )
            .mappings()
            .fetchone()
        )

        if not dash:
            raise HTTPException(status_code=404, detail="Dashboard not found")

        # Получаем виджеты
        widgets_rows = (
            conn.execute(
                text(
                    "SELECT * FROM widgets WHERE dashboard_id = :id ORDER BY created_at"
                ),
                {"id": dashboard_id},
            )
            .mappings()
            .all()
        )

        widgets_response = []
        for w in widgets_rows:
            # Для каждого виджета берем послежние данные (снапшот)
            snap = (
                conn.execute(
                    text(
                        "SELECT data, created_at FROM widget_snapshots WHERE widget_id = :wid ORDER BY created_at DESC LIMIT 1"
                    ),
                    {"wid": w["id"]},
                )
                .mappings()
                .fetchone()
            )

            w_dict = dict(w)
            w_dict["last_snapshot"] = dict(snap) if snap else None
            widgets_response.append(w_dict)

    return {**dict(dash), "widgets": widgets_response}


@router.delete("/{dashboard_id}")
def delete_dashboard(dashboard_id: str, engine: Engine = Depends(get_db_engine)):
    """удалить дашборд (каскадно удалятся виджеты)."""
    with engine.begin() as conn:
        res = conn.execute(
            text("DELETE FROM dashboards WHERE id = :id"), {"id": dashboard_id}
        )
        if res.rowcount == 0:
            raise HTTPException(status_code=404, detail="Dashboard not found")
    return {"status": "deleted", "id": dashboard_id}


# добавление виджета
@router.post("/{dashboard_id}/widgets")
def add_widget(
    dashboard_id: str, widget: WidgetCreate, engine: Engine = Depends(get_db_engine)
):
    try:
        with engine.begin() as conn:
            w_result = (
                conn.execute(
                    text(
                        """
                INSERT INTO widgets (dashboard_id, title, sql_query, chart_type, chart_config, insight_text) 
                VALUES (:did, :title, :sql, :ctype, CAST(:cconf AS jsonb), :insight) 
                RETURNING id
                """
                    ),
                    {
                        "did": dashboard_id,
                        "title": widget.title,
                        "sql": widget.sql_query,
                        "ctype": widget.chart_type,
                        "cconf": json.dumps(widget.chart_config),
                        "insight": widget.insight_text,
                    },
                )
                .mappings()
                .fetchone()
            )

            new_widget_id = w_result["id"]

            conn.execute(
                text(
                    """
                INSERT INTO widget_snapshots (widget_id, data, row_count)
                VALUES (:wid, CAST(:data AS jsonb), :count)
                """
                ),
                {
                    "wid": new_widget_id,
                    "data": json.dumps(widget.data, default=str),
                    "count": len(widget.data),
                },
            )

        return {"status": "success", "widget_id": new_widget_id}

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.delete("/widgets/{widget_id}")
def delete_widget(widget_id: str, engine: Engine = Depends(get_db_engine)):
    """удалить виджет"""
    with engine.begin() as conn:
        res = conn.execute(
            text("DELETE FROM widgets WHERE id = :id"), {"id": widget_id}
        )
        if res.rowcount == 0:
            raise HTTPException(status_code=404, detail="Widget not found")
    return {"status": "deleted", "id": widget_id}


@router.post("/widgets/{widget_id}/refresh")
def refresh_widget_data(widget_id: str, engine: Engine = Depends(get_db_engine)):
    """
    Обновить данные виджета:
    1. Берет сохраненный SQL.
    2. Выполняет его заново.
    3. Создает новый Snapshot.
    """
    try:
        # берём sql
        with engine.connect() as conn:
            widget = (
                conn.execute(
                    text("SELECT sql_query FROM widgets WHERE id = :id"),
                    {"id": widget_id},
                )
                .mappings()
                .fetchone()
            )

        if not widget:
            raise HTTPException(status_code=404, detail="Widget not found")

        sql_query = widget["sql_query"]

        # выполняем sql
        with engine.connect() as conn:
            df = pd.read_sql(sql_query, conn)

        data_records = []
        if not df.empty:
            df_clean = df.replace({np.nan: None})
            data_records = df_clean.to_dict(orient="records")

        # новый снапшот
        with engine.begin() as conn:
            conn.execute(
                text(
                    """
                INSERT INTO widget_snapshots (widget_id, data, row_count)
                VALUES (:wid, CAST(:data AS jsonb), :count)
                """
                ),
                {
                    "wid": widget_id,
                    "data": json.dumps(data_records, default=str),
                    "count": len(data_records),
                },
            )

        return {"status": "refreshed", "rows_count": len(data_records)}

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Refresh failed: {str(e)}")
