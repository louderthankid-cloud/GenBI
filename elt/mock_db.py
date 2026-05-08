import os
import json
from typing import Any
from datetime import datetime

_sources: dict[str, dict] = {}
_source_tables: dict[str, dict] = {}

MOCK_DB_FILE = "mock_registry_state.json"


class MockRegistry:
    @staticmethod
    def save_state():
        """Сохраняем текущее состояние в файл для удобного просмотра глазами"""
        state = {"sources": _sources, "source_tables": _source_tables}
        with open(MOCK_DB_FILE, "w", encoding="utf-8") as f:
            json.dump(state, f, indent=4, ensure_ascii=False)

    @staticmethod
    async def register_source(
        source_id: str, description: str, status: str = "PENDING"
    ) -> str:
        _sources[source_id] = {
            "id": source_id,
            "description": description,
            "extract_code_python": "",
            "transform_code_sql": "",
            "status": status,
            "error_message": None,
            "created_at": datetime.utcnow().isoformat(),
        }
        MockRegistry.save_state()
        return source_id

    @staticmethod
    async def update_status(source_id: str, status: str, error: str | None) -> None:
        if source_id in _sources:
            _sources[source_id]["status"] = status
            _sources[source_id]["error_message"] = error
            MockRegistry.save_state()

    @staticmethod
    async def update_codes(source_id: str, py_code: str, sql_code: str) -> None:
        if source_id in _sources:
            if py_code:
                _sources[source_id]["extract_code_python"] = py_code
            if sql_code:
                _sources[source_id]["transform_code_sql"] = sql_code
            MockRegistry.save_state()

    @staticmethod
    async def register_table(
        table_id: str,
        source_id: str,
        original_name: str,
        db_table_name: str,
        semantic_schema: dict[str, Any],
        row_count: int,
    ) -> None:
        """Регистрирует конкретную таблицу и её паспорт, привязывая к источнику"""
        _source_tables[table_id] = {
            "id": table_id,
            "source_id": source_id,
            "original_name": original_name,  # e.g., "users"
            "db_table_name": db_table_name,  # e.g., "src_abc_users"
            "semantic_schema": semantic_schema,  # Паспорт ИМЕННО ЭТОЙ таблицы
            "row_count": row_count,
        }
        MockRegistry.save_state()

    @staticmethod
    async def get_source(source_id: str) -> dict | None:
        return _sources.get(source_id)

    @staticmethod
    async def get_tables_for_source(source_id: str) -> list[dict]:
        return [t for t in _source_tables.values() if t["source_id"] == source_id]
