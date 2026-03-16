from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import Engine, text, inspect
from sqlalchemy.ext.asyncio import AsyncEngine
from ...api.dependencies import get_db_engine
from ...core.config import settings
from ...db.registry import create_registry_table
from ...db.dashboard_schema import create_dashboard_tables

router = APIRouter()


@router.delete("/reset-db")
async def reset_database(engine: AsyncEngine = Depends(get_db_engine)):
    """
    Удаляет все таблицы данных и очищает реестр.
    После удаления сразу пересоздает пустую таблицу реестра.
    """
    if not settings.DEBUG_MODE:
        raise HTTPException(status_code=403, detail="Not allowed in production")

    try:
        async with engine.connect() as conn:

            def get_tables(sync_conn):
                return inspect(sync_conn).get_table_names()

            all_tables = await conn.run_sync(get_tables)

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
            await create_registry_table(engine)
            await create_dashboard_tables(engine)
            return {"message": "Database is clean, registry ensured."}

        async with engine.begin() as conn:
            await conn.execute(text("SET session_replication_role = 'replica';"))

            for table in tables_to_drop:
                await conn.execute(text(f"DROP TABLE IF EXISTS {table} CASCADE"))
                print(f"Dropped table: {table}")

            await conn.execute(text("SET session_replication_role = 'origin';"))

        # Сразу после удаления воссоздаем системную таблицу
        await create_registry_table(engine)
        await create_dashboard_tables(engine)

        return {
            "message": f"Dropped tables: {tables_to_drop}. Registry and Dashboard tables recreated."
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
