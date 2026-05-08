import json
import pandas as pd
from typing import Any
from .llm_client import submit_prompt


async def analyze_columns(
    df_head: pd.DataFrame, user_description: str
) -> dict[str, Any]:
    """
    Превратить технические имена колонок в бизнес-описание JSON.

    INPUTS: df_head (Sample DataFrame), user_description (Context).
    OUTPUTS: dict (Mapping: original_col -> {semantic_name, type, description}).
    """

    columns = list(df_head.columns)
    sample_data = df_head.to_dict(orient="records")[:3]

    raw_response = await submit_prompt(
        template_name="semantic_schema",
        context_vars={
            "user_description": user_description,
            "columns": columns,
            "sample_data": sample_data,
        },
        task_name="semantic_analysis",
        json_mode=True,
    )

    # фикс
    start_idx = raw_response.find("{")
    end_idx = raw_response.rfind("}")

    if start_idx != -1 and end_idx != -1:
        clean_response = raw_response[start_idx : end_idx + 1]
    else:
        clean_response = raw_response

    try:
        return json.loads(clean_response)
    except json.JSONDecodeError as e:
        print(f"\n[WARNING] LLM вернула невалидный JSON для схемы колонок: {e}")
        print(f"[LLM OUTPUT]:\n{raw_response}\n")
        return {"columns": {}}

    # return json.loads(raw_response)
