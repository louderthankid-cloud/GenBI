import os
import shutil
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
from sqlalchemy import Engine
from ...core.config import settings
from ...api.dependencies import get_db_engine
from ...services import data_loader
from ...db import registry
from ...schemas.source import SourceResponse
from ...services.data_loader import init_ingestion, process_data_task

router = APIRouter()


@router.post("/upload/csv")
def upload_csv(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    description: str = Form(...),
    engine: Engine = Depends(get_db_engine),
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

        info = data_loader.init_ingestion(engine, file.filename, description, "csv")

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
async def list_data_sources(engine: Engine = Depends(get_db_engine)):
    """
    Получить список источников.
    """
    return registry.list_sources(engine)
