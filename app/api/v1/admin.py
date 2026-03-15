from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import Engine, text, inspect
from ...api.dependencies import get_db_engine
from ...core.config import settings
from ...db.registry import create_registry_table
from ...db.dashboard_schema import create_dashboard_tables

router = APIRouter()


@router.delete("/reset-db")
def reset_database(engine: Engine = Depends(get_db_engine)):
    """
    Удаляет все таблицы данных и очищает реестр.
    После удаления сразу пересоздает пустую таблицу реестра.
    """
    if not settings.DEBUG_MODE:
        raise HTTPException(status_code=403, detail="Not allowed in production")

    try:
        inspector = inspect(engine)
        all_tables = inspector.get_table_names()

        system_tables = [
            "data_sources_registry",
            "widget_snapshots",
            "widgets",
            "dashboards",
        ]

        # Находим таблицы для удаления
        tables_to_drop = [
            t for t in all_tables if t.startswith("raw_") or t in system_tables
        ]

        if not tables_to_drop:
            create_registry_table(engine)
            create_dashboard_tables(engine)
            return {"message": "Database is clean, registry ensured."}

        with engine.begin() as conn:
            conn.execute(text("SET session_replication_role = 'replica';"))

            for table in tables_to_drop:
                conn.execute(text(f"DROP TABLE IF EXISTS {table} CASCADE"))
                print(f"Dropped table: {table}")

            conn.execute(text("SET session_replication_role = 'origin';"))

        # Сразу после удаления воссоздаем системную таблицу
        create_registry_table(engine)
        create_dashboard_tables(engine)

        return {
            "message": f"Dropped tables: {tables_to_drop}. Registry and Dashboard tables recreated."
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
