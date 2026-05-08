from sqlalchemy.ext.asyncio import AsyncEngine
from .base_connector import BaseGenerativeConnector
from .mock_db import MockRegistry


class GenerativeFactory:
    """
    Паттерн Factory для создания готовых к запуску коннекторов.
    """

    @staticmethod
    async def build_connector(
        source_id: str, engine: AsyncEngine
    ) -> BaseGenerativeConnector:
        # пока обращаемся к фейку
        record = await MockRegistry.get_source(source_id)
        test_db_url = "sqlite:///etl_test.db"

        if not record or not record.get("generated_code"):
            raise ValueError(f"Source {source_id} not found or has no code")
        return BaseGenerativeConnector(
            db_url=test_db_url,
            source_id=source_id,
            generated_code=record["generated_code"],
        )
