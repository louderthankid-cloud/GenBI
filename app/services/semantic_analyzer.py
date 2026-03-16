import json
import pandas as pd
from typing import Dict, Any
from .llm_client import submit_prompt


async def analyze_columns(
    df_head: pd.DataFrame, user_description: str
) -> Dict[str, Any]:
    """
    Превратить технические имена колонок в бизнес-описание JSON.

    INPUTS: df_head (Sample DataFrame), user_description (Context).
    OUTPUTS: Dict (Mapping: original_col -> {semantic_name, type, description}).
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
    return json.loads(raw_response)
    ''' #старый подход
    system_prompt = """
   You are a Data Architect. Analyze the given table sample and user description.
   For each column, provide a semantic mapping:
   - 'semantic_name': A clear, English business name (e.g., 'quantity' instead of 'kol_vo').
   - 'type': One of 'string', 'date', 'number', 'boolean', 'id'.
   - 'description': Short explanation of what the column represents, incorporating user description if relevant.
   User description: {user_description}
   Columns: {columns}
   Sample rows: {sample_data}
   Output a JSON object like:
   {{
     "table_description": "Overall table purpose based on data and user description",
     "columns": {{
       "original_col_name": {{
         "semantic_name": "business_name",
         "type": "type",
         "description": "explanation"
       }},
       ...
     }}
   }}
   Output JSON only.
   """.format(
        user_description=user_description, columns=columns, sample_data=sample_data
    )
    user_prompt = "Analyze the columns and provide the semantic schema."
    raw_response = submit_prompt(system_prompt, user_prompt, json_mode=True)
    return json.loads(raw_response)
    '''
