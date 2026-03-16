from sqlalchemy import Engine, create_engine
from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine
from app.core.config import settings


def get_async_engine(db_url: str) -> AsyncEngine:
    """
    аснхронный движок
    """
    return create_async_engine(
        db_url,
        pool_size=settings.POSTGRES_POOL_SIZE,
        max_overflow=settings.POSTGRES_MAX_OVERFLOW,
        pool_pre_ping=True,
    )


def get_sync_engine(db_url: str) -> Engine:
    """
    синхронный движок для пандаса, так как он не работает с асинхронным
    """
    return create_engine(
        db_url,
        pool_size=settings.POSTGRES_POOL_SIZE,
        max_overflow=settings.POSTGRES_MAX_OVERFLOW,
        pool_pre_ping=True,
        # echo=settings.DEBUG_MODE # Можно включить для отладки SQL
    )
