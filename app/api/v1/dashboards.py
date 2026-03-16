from fastapi import APIRouter, Depends, HTTPException
from fastapi.concurrency import run_in_threadpool
from sqlalchemy import Engine, text
from sqlalchemy.ext.asyncio import AsyncEngine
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
async def list_dashboards(engine: AsyncEngine = Depends(get_db_engine)):
    """список всех дашбордов"""
    async with engine.connect() as conn:
        result = await conn.execute(
            text(
                "SELECT id, title, description, created_at FROM dashboards ORDER BY created_at DESC"
            )
        )
        result = result.mappings().all()

    return result


# создание борда
@router.post("/", response_model=DashboardResponse)
async def create_dashboard(
    dash: DashboardCreate, engine: AsyncEngine = Depends(get_db_engine)
):
    async with engine.begin() as conn:
        result = await conn.execute(
            text(
                "INSERT INTO dashboards (title, description) VALUES (:title, :desc) RETURNING id, created_at"
            ),
            {"title": dash.title, "desc": dash.description},
        )
        result = result.mappings().fetchone()

    return {
        "id": result["id"],
        "title": dash.title,
        "description": dash.description,
        "created_at": result["created_at"],
        "widgets": [],
    }


# получение дашборда
@router.get("/{dashboard_id}", response_model=DashboardResponse)
async def get_dashboard(
    dashboard_id: str, engine: AsyncEngine = Depends(get_db_engine)
):
    async with engine.connect() as conn:
        # Получаем сам дашборд
        dash = await conn.execute(
            text("SELECT * FROM dashboards WHERE id = :id"), {"id": dashboard_id}
        )
        dash = dash.mappings().fetchone()

        if not dash:
            raise HTTPException(status_code=404, detail="Dashboard not found")

        # Получаем виджеты
        widgets_rows = await conn.execute(
            text("SELECT * FROM widgets WHERE dashboard_id = :id ORDER BY created_at"),
            {"id": dashboard_id},
        )
        widgets_rows = widgets_rows.mappings().all()

        widgets_response = []
        for w in widgets_rows:
            # Для каждого виджета берем послежние данные (снапшот)
            snap = await conn.execute(
                text(
                    "SELECT data, created_at FROM widget_snapshots WHERE widget_id = :wid ORDER BY created_at DESC LIMIT 1"
                ),
                {"wid": w["id"]},
            )
            snap = snap.mappings().fetchone()

            w_dict = dict(w)
            w_dict["last_snapshot"] = dict(snap) if snap else None
            widgets_response.append(w_dict)

    return {**dict(dash), "widgets": widgets_response}


@router.delete("/{dashboard_id}")
async def delete_dashboard(
    dashboard_id: str, engine: AsyncEngine = Depends(get_db_engine)
):
    """удалить дашборд (каскадно удалятся виджеты)."""
    async with engine.begin() as conn:
        res = await conn.execute(
            text("DELETE FROM dashboards WHERE id = :id"), {"id": dashboard_id}
        )

        if res.rowcount == 0:
            raise HTTPException(status_code=404, detail="Dashboard not found")

    return {"status": "deleted", "id": dashboard_id}


# добавление виджета
@router.post("/{dashboard_id}/widgets")
async def add_widget(
    dashboard_id: str,
    widget: WidgetCreate,
    engine: AsyncEngine = Depends(get_db_engine),
):
    try:
        async with engine.begin() as conn:
            w_result = await conn.execute(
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
            w_result = w_result.mappings().fetchone()

            new_widget_id = w_result["id"]

            await conn.execute(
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
async def delete_widget(widget_id: str, engine: AsyncEngine = Depends(get_db_engine)):
    """удалить виджет"""
    async with engine.begin() as conn:
        res = await conn.execute(
            text("DELETE FROM widgets WHERE id = :id"), {"id": widget_id}
        )

        if res.rowcount == 0:
            raise HTTPException(status_code=404, detail="Widget not found")

    return {"status": "deleted", "id": widget_id}


@router.post("/widgets/{widget_id}/refresh")
async def refresh_widget_data(
    widget_id: str,
    engine: AsyncEngine = Depends(get_db_engine),
):
    """
    Обновить данные виджета:
    1. Берет сохраненный SQL.
    2. Выполняет его заново.
    3. Создает новый Snapshot.
    """
    try:
        # берём sql
        async with engine.connect() as conn:
            result = await conn.execute(
                text("SELECT sql_query FROM widgets WHERE id = :id"), {"id": widget_id}
            )
            widget = result.mappings().fetchone()

        if not widget:
            raise HTTPException(status_code=404, detail="Widget not found")

        sql_query = widget["sql_query"]

        # выполняем sql
        async with engine.connect() as conn:

            def _fetch_data(sync_conn):
                return pd.read_sql(sql_query, sync_conn)

            df = await conn.run_sync(_fetch_data)

        data_records = []
        if not df.empty:
            df_clean = df.replace({np.nan: None})
            data_records = df_clean.to_dict(orient="records")

        # новый снапшот
        async with engine.begin() as conn:
            await conn.execute(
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
