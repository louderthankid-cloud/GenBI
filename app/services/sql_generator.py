import json
from sqlalchemy import Engine, text, inspect
from sqlalchemy.ext.asyncio import AsyncEngine
from typing import Dict, Any
import re

from ..db import registry
from .llm_client import submit_prompt
from .security import validate_and_format_sql


async def generate_sql_query(engine: AsyncEngine, user_question: str) -> str:
    """
    Преобразовать вопрос пользователя в SQL запрос на основе семантической схемы.

    INPUTS: engine, user_question.
    OUTPUTS: str (SQL query).
    """
    sources = await registry.list_sources(engine)

    ready_sources = [s for s in sources if s["status"] == "READY"]
    if not ready_sources:
        raise ValueError("No data available")

    tables_context = []
    async with engine.connect() as conn:
        for source in ready_sources:
            table_name = source["table_name_in_db"]
            semantic_schema = source.get("semantic_schema", {})

            if semantic_schema and "columns" in semantic_schema:
                cols_semantic = semantic_schema["columns"]
            else:
                cols_semantic = semantic_schema or {}

            try:

                def get_cols(sync_conn):
                    return inspect(sync_conn).get_columns(table_name)

                real_columns_info = await conn.run_sync(get_cols)
                # real_columns_info = inspector.get_columns(table_name)
            except Exception as e:
                print(f"Error inspecting table {table_name}: {e}")
                continue

            enriched_columns = {}

            for col in real_columns_info:
                col_name = col["name"]
                real_type = str(col["type"])

                sem_data = (
                    cols_semantic.get(col_name)
                    or cols_semantic.get(col_name.lower())
                    or {}
                )

                if isinstance(sem_data, str):
                    sem_description = sem_data
                    sem_type = "UNKNOWN"
                else:
                    sem_description = sem_data.get("description", "")
                    sem_type = sem_data.get("semantic_type", "UNKNOWN")

                enriched_columns[col_name] = {
                    "real_type": real_type,
                    "semantic_type": sem_type,
                    "description": sem_description,
                }

            tables_context.append(
                {
                    "name": source["table_name_in_db"],
                    "description": source.get("description", ""),
                    "columns": enriched_columns,
                    # "schema": source.get("semantic_schema", {}),
                }
            )

    print(
        f"DEBUG: Prepared tables context for LLM: {json.dumps(tables_context, indent=2)}"
    )

    raw_sql = await submit_prompt(
        template_name="sql_query",
        context_vars={"tables": tables_context, "question": user_question},
        task_name="sql_generation",
        json_mode=False,
    )

    print("raw_sql:", raw_sql)

    # валидация
    code_blocks = re.findall(
        r"```(?:sql)?\s*(.*?)```", raw_sql, re.DOTALL | re.IGNORECASE
    )
    extracted_sql = ""

    if code_blocks:
        for block in code_blocks:
            if "select" in block.lower():
                extracted_sql = block.strip()
                break

        if not extracted_sql:
            extracted_sql = code_blocks[-1].strip()
    else:
        extracted_sql = raw_sql.strip()

    if extracted_sql.lower().startswith("sql"):
        extracted_sql = extracted_sql[3:].strip()

    print(f"DEBUG: extracted_sql: {extracted_sql}")
    if not extracted_sql:
        raise ValueError("Failed to extract SQL query from LLM response")

    """
    # raw_sql = re.sub(r"```sql|```", "", raw_sql).strip()
    match = re.search(r"```(?:sql)?\s*(.*?)```", raw_sql, re.DOTALL | re.IGNORECASE)
    if match:
        raw_sql = match.group(1).strip()
    else:
        raw_sql = raw_sql.strip()
    """
    allowed_tables = [s["table_name_in_db"] for s in ready_sources]

    validated_sql = validate_and_format_sql(extracted_sql, allowed_tables)

    # print("validated_sql:", validated_sql)

    return validated_sql
