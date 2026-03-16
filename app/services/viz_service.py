import json
import pandas as pd
from typing import Dict, Any
import re

from pydantic_core import ValidationError

from app.services.llm_client import submit_prompt
from app.schemas.viz import VizSchema


async def generate_visualization(
    df: pd.DataFrame, user_question: str
) -> Dict[str, Any]:
    """
    генерим конфиг
    """
    if df.empty:
        return {"config": None, "error": "No data"}

    sample_data = df.head(5).to_dict(orient="records")

    # Запрос
    try:
        raw_response = await submit_prompt(
            template_name="chart_config",
            context_vars={"question": user_question, "data_sample": sample_data},
            task_name="visualization",
            json_mode=True,
        )

        clean_response = raw_response.replace("```json", "").replace("```", "").strip()

        start_idx = clean_response.find("{")
        end_idx = clean_response.rfind("}")

        if start_idx != -1 and end_idx != -1:
            clean_response = clean_response[start_idx : end_idx + 1]

        # print(f"DEBUG: Clean JSON for viz: {clean_response[:50]}...")

        intent_dict = json.loads(clean_response)

        try:
            schema = VizSchema(**intent_dict)
        except ValidationError as e:
            print(f"Viz pydantic валидация не прошла: {e}. таблицу возвращаем.")
            return {
                "config": {"chart_type": "table", "reasoning": "Invalid LLM config"},
                "error": None,
            }

        if schema.chart_type == "table":
            return {
                "config": {"chart_type": "table", "reasoning": schema.reasoning},
                "error": None,
            }

        clean_config = schema.model_dump(exclude_none=True)

        return {"config": clean_config, "error": None}

    except Exception as e:
        print(f"Visualization Generation Failed: {e}")
        return {"config": None, "error": str(e)}
