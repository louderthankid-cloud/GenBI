import json
from sqlalchemy import Engine, text
from sqlalchemy.ext.asyncio import AsyncEngine
from typing import List, Dict, Any, Optional
from uuid import uuid4
from datetime import datetime


async def create_registry_table(engine: AsyncEngine) -> None:
    """
    Создать системную таблицу 'data_sources_registry', если она не существует.

    INPUTS: engine (SQLAlchemy Engine).
    OUTPUTS: None.
    """
    create_sql = """
    CREATE TABLE IF NOT EXISTS data_sources_registry (
        id VARCHAR(36) PRIMARY KEY,
        original_filename VARCHAR(255) NOT NULL,
        table_name_in_db VARCHAR(64) UNIQUE NOT NULL,
        source_type VARCHAR(20) NOT NULL,
        status VARCHAR(20) DEFAULT 'PENDING',
        description TEXT,
        semantic_schema JSONB,
        error_message TEXT,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    );
    """
    async with engine.begin() as conn:
        await conn.execute(text(create_sql))


async def register_source(
    engine: AsyncEngine,
    filename: str,
    table_name: str,
    source_type: str,
    description: str,
) -> str:
    """
    Создать запись о новом источнике данных.

    INPUTS: engine, filename, table_name, source_type, description.
    OUTPUTS: source_id (str) - UUID of the new record.
    """
    source_id = str(uuid4())
    sql = """
    INSERT INTO data_sources_registry (id, original_filename, table_name_in_db, source_type, description, status)
    VALUES (:id, :filename, :table_name, :source_type, :description, 'PENDING')
    """
    async with engine.begin() as conn:
        await conn.execute(
            text(sql),
            {
                "id": source_id,
                "filename": filename,
                "table_name": table_name,
                "source_type": source_type,
                "description": description,
            },
        )
    return source_id


async def update_semantic_schema(
    engine: AsyncEngine, source_id: str, schema_json: Dict[str, Any]
) -> None:
    """
    Сохранить семантический анализ (паспорт таблицы).

    INPUTS: engine, source_id, schema_json (dict).
    OUTPUTS: None.
    """
    sql = """
            UPDATE data_sources_registry 
            SET semantic_schema = :schema 
            WHERE id = :id
            """
    async with engine.begin() as conn:
        await conn.execute(
            text(sql), {"schema": json.dumps(schema_json), "id": source_id}
        )


async def update_status(
    engine: AsyncEngine, source_id: str, status: str, error: Optional[str] = None
) -> None:
    """
    Обновить статус обработки.

    INPUTS: engine, source_id, status (e.g., 'READY', 'ERROR'), error (optional string).
    OUTPUTS: None.
    """
    sql = """
            UPDATE data_sources_registry 
            SET status = :status, error_message = :error 
            WHERE id = :id
            """
    async with engine.begin() as conn:
        await conn.execute(
            text(sql), {"status": status, "error": error, "id": source_id}
        )
        # await conn.commit()


async def list_sources(engine: AsyncEngine) -> List[Dict[str, Any]]:
    """
    Получить список всех источников.

    INPUTS: engine.
    OUTPUTS: List of dicts (all columns from registry).
    """
    sql = "SELECT * FROM data_sources_registry ORDER BY created_at DESC"
    async with engine.connect() as conn:
        result = await conn.execute(text(sql))
        return [dict(row._mapping) for row in result]
