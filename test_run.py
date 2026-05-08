import asyncio
import json
from elt.orchestrator import AgentOrchestrator
from elt.mock_db import MockRegistry


async def main():
    print("=== Старт тестирования ETL ===")

    prompt = """
    Fetch the historical daily weather for London for the past 14 days from the Open-Meteo API: https://api.open-meteo.com/v1/forecast?latitude=51.5085&longitude=-0.1257&past_days=14&daily=temperature_2m_max,precipitation_sum. The API returns arrays of data (time, temperatures, precipitation) inside the 'daily' object. You MUST iterate through these arrays simultaneously (e.g., using Python's zip) to create a list of dictionaries, where each dictionary represents a single day with its date, max temperature, and precipitation.
    """

    orchestrator = AgentOrchestrator()

    try:
        source_id = await orchestrator.create_new_source(
            user_prompt=prompt, engine=None
        )

        # Получаем инфу о самом источнике
        source_record = await MockRegistry.get_source(source_id)

        # Получаем список всех созданных таблиц для этого источника
        tables = await MockRegistry.get_tables_for_source(source_id)

        print("\создан источник.")
        print(f"ID источника: {source_id}")

        print("\n" + "=" * 40)
        print("сгенерированный код extract:")
        print("=" * 40)
        print(source_record.get("extract_code_python", "Код не найден"))

        print("\n" + "=" * 40)
        print("сгенерированный sql код:")
        print("=" * 40)
        print(source_record.get("transform_code_sql", "Код не найден"))

        print(f"\n--- итоговые чистые таблицы ({len(tables)} шт.) ---")
        for tbl in tables:
            print(f"\nОригинальное имя: {tbl['original_name']}")
            print(f"Имя в базе SQLite: {tbl['db_table_name']}")
            print(f"Загружено строк: {tbl['row_count']}")
            print("Семантический паспорт (схема):")
            print(json.dumps(tbl["semantic_schema"], indent=2, ensure_ascii=False))

    except Exception as e:
        print(f"\nошибка: {e}")
        import traceback

        traceback.print_exc()  # Чтобы видеть, где именно упало


if __name__ == "__main__":
    asyncio.run(main())
