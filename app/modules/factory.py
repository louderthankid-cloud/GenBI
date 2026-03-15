from typing import Type
from .base import BaseDataSource
from .csv_source import CsvSource
from .api_source import ApiSource


def get_datasource_class(source_type: str) -> Type[BaseDataSource]:
    """
    Возвращает класс источника данных по строковому идентификатору.
    """
    sources_map = {
        "csv": CsvSource,
        "api": ApiSource,
        # можно добавить будет: 'db': DbSource, 'excel': ExcelSource, etc.
    }

    source_class = sources_map.get(source_type.lower())

    if not source_class:
        raise ValueError(
            f"Unsupported source type: '{source_type}'. Available: {list(sources_map.keys())}"
        )

    return source_class
