import os
import traceback
from uuid import uuid4
from sqlalchemy import Engine, create_engine, text
import pandas as pd
from typing import Any, Dict, Union
from ..db import registry
from ..modules.factory import get_datasource_class
from .semantic_analyzer import analyze_columns


def init_ingestion(
    engine: Engine, filename: str, description: str, source_type: str = "csv"
) -> Dict[str, str]:
    """
    Единая точка входа для регистрации. Генерирует ID и Table Name.

    INPUTS: engine, filename, description, source_type.
    OUTPUTS: dict {'id': str, 'table_name': str}.
    """
    # source_id = str(uuid4())
    temp_id_part = str(pd.Timestamp.now().timestamp()).replace(".", "")[-8:]
    clean_type = source_type.replace(" ", "_").lower()
    table_name = f"raw_{clean_type}_{temp_id_part}"

    # Регистрация в базе
    source_id = registry.register_source(
        engine, filename, table_name, source_type, description
    )

    return {"id": source_id, "table_name": table_name}


def process_data_task(
    db_url: str,
    source_id: str,
    table_name: str,
    source_type: str,
    source_input: Union[str, Dict[str, Any]],
    user_description: str,
):
    """
    Универсальная фоновая задача: Чтение -> Запись -> Анализ -> Очистка.

    INPUTS: db_url, source_id, table_name, source_type, source_input, user_description.
    OUTPUTS: None (Side effects in DB).
    """
    local_engine = create_engine(db_url, pool_pre_ping=True)

    try:
        SourceClass = get_datasource_class(source_type)
        source = SourceClass()

        registry.update_status(local_engine, source_id, "UPLOADING")

        rows_count = 0

        for df_chunk in source.fetch_data(source_input):
            df_chunk.to_sql(table_name, local_engine, if_exists="append", index=False)
            rows_count += len(df_chunk)

        print(f"Uploaded {rows_count} rows to {table_name}")
        registry.update_status(local_engine, source_id, "ANALYZING")

        sample = pd.read_sql(f"SELECT * FROM {table_name} LIMIT 5", local_engine)
        schema = analyze_columns(sample, user_description)
        registry.update_semantic_schema(local_engine, source_id, schema)

        registry.update_status(local_engine, source_id, "READY")

    except Exception as e:
        print(f"Error processing source {source_id}: {e}")
        print(traceback.format_exc())
        registry.update_status(local_engine, source_id, "ERROR", str(e))

    finally:
        if (
            source_type == "csv"
            and isinstance(source_input, str)
            and os.path.exists(source_input)
        ):
            try:
                os.remove(source_input)
                print(f"Deleted temp file: {source_input}")
            except OSError as e:
                print(f"Error deleting temp file: {e}")

        local_engine.dispose()
