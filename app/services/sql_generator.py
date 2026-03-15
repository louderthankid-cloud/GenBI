import json
from sqlalchemy import Engine, text, inspect
from typing import Dict, Any
import re

from ..db import registry
from .llm_client import submit_prompt
from .security import validate_and_format_sql


def generate_sql_query(engine: Engine, user_question: str) -> str:
    """
    Преобразовать вопрос пользователя в SQL запрос на основе семантической схемы.

    INPUTS: engine, user_question.
    OUTPUTS: str (SQL query).
    """
    sources = registry.list_sources(engine)
    inspector = inspect(engine)

    ready_sources = [s for s in sources if s["status"] == "READY"]
    if not ready_sources:
        raise ValueError("No data available")

    tables_context = []
    for source in ready_sources:
        table_name = source["table_name_in_db"]
        semantic_schema = source.get("semantic_schema", {})

        if semantic_schema and "columns" in semantic_schema:
            cols_semantic = semantic_schema["columns"]
        else:
            cols_semantic = semantic_schema or {}

        try:
            real_columns_info = inspector.get_columns(table_name)
        except Exception as e:
            print(f"Error inspecting table {table_name}: {e}")
            continue

        enriched_columns = {}

        for col in real_columns_info:
            col_name = col["name"]
            real_type = str(col["type"])

            sem_data = (
                cols_semantic.get(col_name) or cols_semantic.get(col_name.lower()) or {}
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

    raw_sql = submit_prompt(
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


def execute_and_analyze(engine: Engine, sql_query: str) -> Dict[str, Any]:
    """
    Выполнить SQL и определить способ визуализации.

    INPUTS: engine, sql_query.
    OUTPUTS: Dict {'sql': str, 'data': List[dict], 'chart_config': dict, 'error': str}.
    """
    try:
        with engine.connect() as conn:
            result = conn.execute(text(sql_query))
            # rows = [dict(row) for row in result.fetchall()]
            rows = [dict(row) for row in result.mappings().all()]

        if not rows:
            return {"sql": sql_query, "data": [], "chart_config": None}

        sample_row = rows[0]
        num_cols = len(sample_row)
        col_types = {k: type(v).__name__ for k, v in sample_row.items()}

        chart_type = "table"  # Default
        if num_cols == 2:
            keys = list(sample_row.keys())
            t1 = col_types[keys[0]]
            t2 = col_types[keys[1]]

            has_number = "int" in t1 or "float" in t1 or "int" in t2 or "float" in t2
            has_label = "str" in t1 or "str" in t2 or "date" in t1 or "date" in t2

            if has_number and has_label:
                chart_type = "bar"

        json_safe_rows = json.loads(json.dumps(rows[:5], default=str))

        raw_config = submit_prompt(
            template_name="chart_config",
            context_vars={"data_sample": json_safe_rows, "chart_type": chart_type},
            task_name="visualization",
            json_mode=True,
        )

        """ #старый подход
        system_prompt = (
            "Generate Chart.js config JSON for data visualization. Output JSON only."
        )
        user_prompt = f"Data sample: {json_safe_rows}. Suggested chart type: {chart_type}. Map columns to labels and datasets."
        raw_config = submit_prompt(system_prompt, user_prompt, json_mode=True)
        """
        chart_config = json.loads(raw_config)

        return {"sql_query": sql_query, "data": rows, "chart_config": chart_config}

    except Exception as e:
        return {
            "sql_query": sql_query,
            "data": [],
            "chart_config": None,
            "error": str(e),
        }
