from sqlalchemy import Engine, create_engine

from app.core.config import settings


def get_engine(db_url: str) -> Engine:
    """
    GOAL: Создать настроенный пул подключений к БД.

    INPUTS: db_url (str) - строка подключения.
    OUTPUTS: sqlalchemy.Engine.
    """
    return create_engine(
        db_url,
        pool_size=settings.POSTGRES_POOL_SIZE,
        max_overflow=settings.POSTGRES_MAX_OVERFLOW,
        pool_pre_ping=True,
        # echo=settings.DEBUG_MODE # Можно включить для отладки SQL
    )
