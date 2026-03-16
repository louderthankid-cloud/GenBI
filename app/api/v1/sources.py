import os
import shutil
import asyncio
from fastapi import (
    APIRouter,
    UploadFile,
    File,
    Form,
    Depends,
    HTTPException,
    BackgroundTasks,
)
from typing import List
from sqlalchemy import Engine, text
from sqlalchemy.ext.asyncio import AsyncEngine
from ...core.config import settings
from ...api.dependencies import get_db_engine
from ...services import data_loader
from ...db import registry
from ...schemas.source import SourceResponse
from ...services.data_loader import init_ingestion, process_data_task

router = APIRouter()


@router.post("/upload/csv")
async def upload_csv(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    description: str = Form(...),
    engine: AsyncEngine = Depends(get_db_engine),
):
    """
    Эндпоинт загрузки CSV.

    INPUTS: file, description, background_tasks, engine.
    OUTPUTS: Dict {'source_id': str}.
    """
    try:
        # Сохраняем файл локально во временную папку
        temp_filename = f"temp_{file.filename}"

        with open(temp_filename, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)

        info = await data_loader.init_ingestion(
            engine, file.filename, description, "csv"
        )

        # Планируем фоновую задачу
        background_tasks.add_task(
            data_loader.process_data_task,
            db_url=settings.DATABASE_URL,
            source_id=info["id"],
            table_name=info["table_name"],
            source_type="csv",
            source_input=temp_filename,
            user_description=description,
        )

        # Возвращаем ID источника
        return {"source_id": info["id"], "table_name": info["table_name"]}
    except Exception as e:
        if "temp_filename" in locals() and os.path.exists(temp_filename):
            os.remove(temp_filename)
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/list", response_model=List[SourceResponse])
async def list_data_sources(engine: AsyncEngine = Depends(get_db_engine)):
    """
    Получить список источников.
    """
    return await registry.list_sources(engine)


@router.delete("/{source_id}")
async def delete_data_source(
    source_id: str, engine: AsyncEngine = Depends(get_db_engine)
):
    """
    удаление конкретного источника
    """
    try:
        async with engine.begin() as conn:
            res = await conn.execute(
                text(
                    "SELECT table_name_in_db FROM data_sources_registry WHERE id = :id"
                ),
                {"id": source_id},
            )
            row = res.mappings().fetchone()

            if not row:
                raise HTTPException(status_code=404, detail="Source not found")

            table_name = row["table_name_in_db"]

            await conn.execute(
                text("DELETE FROM data_sources_registry WHERE id = :id"),
                {"id": source_id},
            )

            if table_name.startswith("raw_"):
                await conn.execute(text(f"DROP TABLE IF EXISTS {table_name} CASCADE"))

        return {"status": "deleted", "id": source_id, "dropped_table": table_name}

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
