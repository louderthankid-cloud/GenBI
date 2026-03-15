from fastapi import UploadFile
from .base import BaseDataSource
import pandas as pd
from typing import Any, Dict, Iterator, Union, List
import requests


class ApiSource(BaseDataSource):  # не уверен пока, как лучше сделать
    """
    Получение данных из внешнего JSON API и преобразование в DataFrame.
    """

    def fetch_data(
        self,
        source_input: Union[str, UploadFile, Dict[str, Any]],
        chunk_size: int = 5000,
    ) -> Iterator[pd.DataFrame]:
        """
        INPUTS: source_input (Must be Dict), chunk_size (Ignored for single request, implies pagination logic in future).
        OUTPUTS: Iterator[pd.DataFrame].
        """
        pass
