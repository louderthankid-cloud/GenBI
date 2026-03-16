from fastapi import APIRouter, Depends, HTTPException
from fastapi.concurrency import run_in_threadpool
from sqlalchemy import Engine, text
from sqlalchemy.ext.asyncio import AsyncEngine
import pandas as pd
import numpy as np
import json

from ...api.dependencies import get_db_engine
from ...services import sql_generator, viz_service, insight_service
from ...schemas.chat import QuestionRequest, QuestionResponse
from ...db import registry

router = APIRouter()

# DEFAULT_DASHBOARD_TITLE = "Auto-Generated Workspace"


@router.post("/ask", response_model=QuestionResponse)
async def ask_question(
    request: QuestionRequest, engine: AsyncEngine = Depends(get_db_engine)
):
    """
    Эндпоинт для вопросов пользователя

    INPUTS: request (question), engine.
    OUTPUTS: QuestionResponse.
    """
    try:
        # Генерируем SQL запрос на основе вопроса
        sql_query = await sql_generator.generate_sql_query(engine, request.question)

        async with engine.connect() as conn:

            def _fetch_data(sync_conn):
                return pd.read_sql(sql_query, sync_conn)

            df = await conn.run_sync(_fetch_data)

        data_records = []
        df_clean = pd.DataFrame()
        if request.include_data:
            df_clean = df.replace({np.nan: None})
            data_records = df_clean.to_dict(orient="records")

        # Генерация Визуализации
        viz_result = {"config": None, "error": None}
        chart_result = None
        if request.include_chart and not df.empty:
            # Можно прокинуть request.render_engine, если viz_service это поддерживает
            viz_result = await viz_service.generate_visualization(df, request.question)
            chart_result = viz_result.get("config")

        print("viz_result:", viz_result)

        insight_text = None
        if request.include_insight and not df.empty:
            # сейчас ищется по всем источникам, потому можно будет переделать
            all_sources = await registry.list_sources(engine)
            combined_schema = {"columns": {}}

            for source in all_sources:
                table_name = source["table_name_in_db"]
                # есть ли имя в регистри таблице
                if table_name in sql_query:
                    src_schema = source.get("semantic_schema", {})
                    cols = src_schema.get("columns", src_schema)
                    if isinstance(cols, dict):
                        combined_schema["columns"].update(cols)

            # Генерация текста
            insight_text = await insight_service.generate_insight(
                df=df, user_question=request.question, semantic_schema=combined_schema
            )

        return QuestionResponse(
            sql_query=sql_query,
            data=data_records,
            chart_config=chart_result,
            insight=insight_text,
            error=viz_result.get("error"),
        )

    except ValueError as e:
        # Ошибки валидации
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        import traceback

        traceback.print_exc()
        # Остальные ошибки
        raise HTTPException(status_code=500, detail=str(e))
