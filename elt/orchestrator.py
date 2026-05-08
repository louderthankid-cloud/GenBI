from sqlalchemy.ext.asyncio import AsyncEngine
from sqlalchemy import create_engine
import asyncio
import pandas as pd
import uuid
import re

from app.services.llm_client import submit_prompt
from .agents.scout_tools import SCOUT_TOOLS

from .mock_db import MockRegistry
from .base_connector import BaseGenerativeConnector
from .sandbox import SandboxExecutor
from app.services.semantic_analyzer import analyze_columns

MAX_RETRIES = 2


class AgentOrchestrator:
    """
    оркестрирует всю агентуру: разведка страницы и данных, кодер и тестировщик
    """

    def __init__(self, test_db_url: str = "sqlite:///etl_test.db"):
        self.db_url = test_db_url

    async def create_new_source(
        self, user_prompt: str, engine: AsyncEngine | None = None
    ) -> str:
        source_id = str(uuid.uuid4())

        await MockRegistry.register_source(
            source_id=source_id,
            description=user_prompt,
            status="SCOUTING",
        )

        connector = BaseGenerativeConnector(self.db_url, source_id)

        try:
            scout_context = await submit_prompt(
                template_name="scout",
                context_vars={"user_prompt": user_prompt},
                task_name="scout",
                tools=SCOUT_TOOLS,
            )

            # el фаза
            await MockRegistry.update_status(source_id, "GENERATING_PYTHON", None)
            raw_mapping, python_code = await self._run_python_phase(
                user_prompt, scout_context, connector
            )

            raw_schema_info = self._get_raw_schema(raw_mapping)

            # t фаза
            await MockRegistry.update_status(source_id, "GENERATING_SQL", None)
            clean_mapping, sql_code = await self._run_sql_phase(
                user_prompt, raw_schema_info, connector, raw_mapping
            )

            # паспорт таблиц генерим
            await MockRegistry.update_status(source_id, "ANALYZING_SCHEMA", None)
            await self._run_semantic_phase(source_id, user_prompt, clean_mapping)

            # сохраняем
            await MockRegistry.update_codes(source_id, python_code, sql_code)
            await MockRegistry.update_status(source_id, "READY", None)

            return source_id

        except Exception as e:
            await MockRegistry.update_status(source_id, "ERROR", str(e))
            raise e

    async def repair_transformation(self, source_id: str, feedback: str) -> None:
        """
        изменение фазы трансформации
        """
        source_record = await MockRegistry.get_source(source_id)
        if not source_record:
            raise ValueError(f"Source {source_id} not found")

        connector = BaseGenerativeConnector(self.db_url, source_id)
        connector.python_code = source_record["extract_code_python"]

        tables = await MockRegistry.get_tables_for_source(source_id)
        raw_mapping = {
            t["original_name"]: t["db_table_name"].replace("clean_", "src_")
            for t in tables
        }

        user_prompt = source_record["description"] + f"\n\nUSER FEEDBACK: {feedback}"
        raw_schema_info = self._get_raw_schema(raw_mapping)

        try:
            clean_mapping, new_sql_code = await self._run_sql_phase(
                user_prompt, raw_schema_info, connector, raw_mapping
            )
            await self._run_semantic_phase(source_id, user_prompt, clean_mapping)

            await MockRegistry.update_codes(
                source_id, connector.python_code, new_sql_code
            )
            await MockRegistry.update_status(source_id, "READY", None)
        except Exception as e:
            await MockRegistry.update_status(source_id, "ERROR", str(e))
            raise e

    async def _run_python_phase(
        self, user_prompt: str, scout_context: str, connector: BaseGenerativeConnector
    ):
        error_log = ""
        previous_code = ""

        for attempt in range(MAX_RETRIES):
            code = await submit_prompt(
                template_name="coder_extractor",
                context_vars={
                    "user_prompt": user_prompt,
                    "scout_context": scout_context,
                    "error_log": error_log,
                    "previous_code": previous_code,
                    "available_libraries": self._get_sandbox_libraries(),
                },
                task_name="coder",
            )
            code = self._extract_code_block(code)
            previous_code = code

            connector.python_code = code

            try:
                raw_mapping = await connector.run_extract_load()
                return raw_mapping, code
            except Exception as e:
                error_log = f"Попытка {attempt+1}:\n{str(e)}\n\n" + error_log
                print(f"\n[Python Error] Попытка {attempt+1}: {str(e)}")
                # print(code, f"\n")

        raise RuntimeError("Не удалось сгенерировать рабочий Python код")

    async def _run_sql_phase(
        self,
        user_prompt: str,
        raw_schema_info: list,
        connector: BaseGenerativeConnector,
        raw_mapping: dict,
    ):
        error_log = ""
        previous_sql = ""

        for attempt in range(MAX_RETRIES):
            sql_code = await submit_prompt(
                template_name="coder_sql",
                context_vars={
                    "user_prompt": user_prompt,
                    "tables_context": raw_schema_info,
                    "error_log": error_log,
                    "previous_sql": previous_sql,
                },
                task_name="coder",
            )
            sql_code = self._extract_code_block(sql_code)
            previous_sql = sql_code

            connector.sql_code = sql_code

            try:
                clean_tables = await connector.run_transform()
                return clean_tables, sql_code
            except Exception as e:
                error_log = f"Попытка {attempt+1}:\n{str(e)}\n\n" + error_log
                print(f"\n[SQL Error] Попытка {attempt+1}: {str(e)}")
                # print(sql_code, f"\n")

        raise RuntimeError("Не удалось сгенерировать рабочий SQL код")

    async def _run_semantic_phase(
        self, source_id: str, user_prompt: str, clean_tables: list[str]
    ):
        sync_engine = create_engine(self.db_url)
        try:
            for db_clean_name in clean_tables:
                original_name = (
                    db_clean_name.replace("clean_fact_", "")
                    .replace("clean_dim_", "")
                    .replace("clean_", "")
                )

                count_df = await asyncio.to_thread(
                    pd.read_sql,
                    f"SELECT COUNT(*) as cnt FROM {db_clean_name}",
                    sync_engine,
                )
                real_row_count = count_df.iloc[0]["cnt"]

                df = await asyncio.to_thread(
                    pd.read_sql, f"SELECT * FROM {db_clean_name} LIMIT 5", sync_engine
                )

                context_desc = f"Table '{original_name}' from source: {user_prompt}"
                schema = await analyze_columns(df, context_desc)

                table_id = str(uuid.uuid4())
                await MockRegistry.register_table(
                    table_id=table_id,
                    source_id=source_id,
                    original_name=original_name,
                    db_table_name=db_clean_name,
                    semantic_schema=schema,
                    row_count=int(real_row_count),
                )
        finally:
            sync_engine.dispose()

    def _get_raw_schema(self, raw_mapping: dict) -> list[dict]:
        """собирает типы и сэмплы из raw таблиц для SQL-кодера."""
        schema_context = []
        sync_engine = create_engine(self.db_url)
        try:
            for orig_name, raw_table_name in raw_mapping.items():
                df = pd.read_sql(f"SELECT * FROM {raw_table_name} LIMIT 3", sync_engine)
                schema_context.append(
                    {
                        "original_name": orig_name,
                        "raw_table": raw_table_name,
                        # "clean_table": raw_table_name.replace("src_", "clean_", 1),
                        "dtypes": df.dtypes.astype(str).to_dict(),
                        "sample_data": df.to_dict(orient="records"),
                    }
                )
        finally:
            sync_engine.dispose()
        return schema_context

    def _extract_code_block(self, text: str) -> str:
        match = re.search(r"```[a-zA-Z]*\s*(.*?)```", text, re.DOTALL | re.IGNORECASE)
        extracted = match.group(1).strip() if match else text.strip()

        if extracted.lower().startswith("sql"):
            extracted = extracted[3:].strip()
        elif extracted.lower().startswith("python"):
            extracted = extracted[6:].strip()

        return extracted

    def _get_sandbox_libraries(self) -> str:
        """читает реки для кодера"""
        try:
            with open("sandbox-requirements.txt", "r") as f:
                libs = [
                    line.split("==")[0].strip()
                    for line in f
                    if line.strip() and not line.startswith("#")
                ]
                return ", ".join(libs)
        except FileNotFoundError:
            return "requests, pandas"
