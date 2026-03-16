from sqlalchemy import Engine
from sqlalchemy.ext.asyncio import AsyncEngine
from functools import lru_cache
from ..core.config import settings
from ..db.connection import get_async_engine

# Глобальная переменная для хранения engine
_engine: Engine = None


@lru_cache()
def get_db_engine() -> AsyncEngine:
    """
    Singleton провайдер для подключения к БД.
    """
    return get_async_engine(settings.ASYNC_DATABASE_URL)
