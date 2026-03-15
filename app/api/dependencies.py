from sqlalchemy import Engine
from functools import lru_cache
from ..core.config import settings
from ..db.connection import get_engine

# Глобальная переменная для хранения engine
_engine: Engine = None


@lru_cache()
def get_db_engine() -> Engine:
    """
    Singleton провайдер для подключения к БД.
    """
    return get_engine(settings.DATABASE_URL)
