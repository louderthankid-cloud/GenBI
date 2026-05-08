from typing import Any
from sqlalchemy.ext.asyncio import AsyncEngine
from sqlalchemy import create_engine, text
import pandas as pd
import asyncio
import json

from .sandbox import SandboxExecutor


class BaseGenerativeConnector:

    def __init__(
        self, db_url: str, source_id: str, python_code: str = "", sql_code: str = ""
    ):
        """
        db_url (str): URL базы данных или не обязательно
        source_id (str): UUID источника из бд
        python_code (str): питон-скрипт для извлечения данных
        sql_code (str): SQL-код для трансформации данных
        """
        self.db_url = db_url  # пока мок
        self.source_id = source_id
        self.python_code = python_code
        self.sql_code = sql_code
        self.short_id = source_id[:6].replace("-", "")

    async def run_full_pipeline(self, engine: AsyncEngine | None = None) -> list[str]:
        """запускает всё: скачивание, загрузка, очистка"""
        raw_tables = await self.run_extract_load(engine)
        clean_tables = await self.run_transform(engine)
        return clean_tables

    async def run_extract_load(
        self, engine: AsyncEngine | None = None
    ) -> dict[str, str]:
        """запускает только скачивание и сохранение сырых данных (E + L)"""
        if not self.python_code:
            raise ValueError("Python code is missing for extraction")

        data = await self._extract()
        raw_table_mapping = await self._load_to_db(data, engine)
        return raw_table_mapping

    async def run_transform(self, engine: AsyncEngine | None = None) -> list[str]:
        """запускает только SQL-очистку внутри бд (T)"""
        if not self.sql_code:
            raise ValueError("SQL code is missing for transformation")

        clean_tables = await self._transform(engine)
        return clean_tables

    async def _extract(self) -> dict[str, list[dict[str, Any]]]:
        """
        e фаза

        код экстракта в песочнице. возвращает словарь с сырыми данными
        """
        executor = SandboxExecutor()
        data = await executor.run_isolated_code(self.python_code)
        return data

    async def _load_to_db(
        self, data: dict[str, list[dict[str, Any]]], engine: AsyncEngine | None
    ) -> dict[str, str]:
        """
        фаза LOAD. итерируется по словарю и кладет сырые данные в БД
        с префиксом 'raw_'.
        """
        sync_engine = create_engine(self.db_url)
        table_mapping = {}

        def _save_data():
            for original_name, rows in data.items():
                if not rows:
                    continue

                df = pd.DataFrame(rows)

                # фикс для sqlite
                for col in df.columns:
                    if df[col].apply(lambda x: isinstance(x, (dict, list))).any():
                        df[col] = df[col].apply(
                            lambda x: (
                                json.dumps(x, ensure_ascii=False)
                                if x is not None
                                else None
                            )
                        )

                safe_name = "".join(
                    c if c.isalnum() else "_" for c in original_name.lower()
                )
                db_table_name = f"src_{self.short_id}_{safe_name}"

                df.to_sql(db_table_name, sync_engine, if_exists="replace", index=False)
                table_mapping[original_name] = db_table_name

        await asyncio.to_thread(_save_data)

        sync_engine.dispose()
        return table_mapping

    async def _transform(self, engine: AsyncEngine | None) -> list[str]:
        """
        фаза TRANSFORM.
        выполнение sql внутри бд для чистки
        """
        sync_engine = create_engine(self.db_url)
        clean_tables = []

        def _execute_sql():
            with sync_engine.begin() as conn:
                statements = [s.strip() for s in self.sql_code.split(";") if s.strip()]

                for stmt in statements:
                    conn.execute(text(stmt))

                res = conn.execute(
                    text(
                        "SELECT name FROM sqlite_master WHERE type='table' AND name LIKE 'clean_%';"
                    )
                )
                clean_tables = [row[0] for row in res.fetchall()]
                return clean_tables

        try:
            clean_tables = await asyncio.to_thread(_execute_sql)

        except Exception as e:
            raise RuntimeError(f"sql transform error: {str(e)}")
        finally:
            sync_engine.dispose()

        return clean_tables
