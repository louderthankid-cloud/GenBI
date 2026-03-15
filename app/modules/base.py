from abc import ABC, abstractmethod
from fastapi import UploadFile
import pandas as pd
from typing import Any, Dict, Iterator, Union


class BaseDataSource(ABC):
    """
    Абстрактный базовый класс для всех модулей источников данных.
    """

    @abstractmethod
    def fetch_data(
        self,
        source_input: Union[str, UploadFile, Dict[str, Any]],
        chunk_size: int = 5000,
    ) -> Iterator[pd.DataFrame]:
        """
        GOAL: Генератор для порционного чтения данных.

        INPUTS:
          - source_input:
              * str: Path to local temp file (background tasks).
              * UploadFile: Direct upload stream (synchronous usage).
              * Dict: Configuration for API/DB sources (url, query, etc).
          - chunk_size: Rows per chunk (default 5000).
        OUTPUTS: Iterator yielding pd.DataFrame.
        """
        pass
