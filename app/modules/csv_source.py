import re
from typing import Dict, Iterator, Union, Any
from .base import BaseDataSource
import pandas as pd
from fastapi import UploadFile
import io


class CsvSource(BaseDataSource):
    """
    Чтение CSV из файла или пути.
    """

    def fetch_data(
        self,
        source_input: Union[str, UploadFile, Dict[str, Any]],
        chunk_size: int = 5000,
    ) -> Iterator[pd.DataFrame]:
        """
        INPUTS: file (UploadFile), chunk_size.
        OUTPUTS: Iterator[pd.DataFrame].
        """
        if isinstance(source_input, str):
            filepath_or_buffer = source_input
        elif isinstance(source_input, UploadFile):
            filepath_or_buffer = source_input.file
        else:
            raise ValueError(f"Unsupported input for CSV source: {type(source_input)}")

        encodings_to_try = ["utf-8", "cp1251", "latin1"]

        for encoding in encodings_to_try:
            try:
                # Читаем чанками
                with pd.read_csv(
                    filepath_or_buffer, chunksize=chunk_size, encoding=encoding
                ) as reader:
                    for chunk in reader:
                        # Стандартизируем
                        chunk.columns = [
                            re.sub(
                                r"[^a-z0-9_]", "", col.strip().lower().replace(" ", "_")
                            )
                            for col in chunk.columns
                        ]
                        yield chunk
                break
            except UnicodeDecodeError:
                if encoding == encodings_to_try[-1]:
                    raise ValueError(
                        f"Failed to decode CSV with encodings: {encodings_to_try}"
                    )

                if hasattr(filepath_or_buffer, "seek"):
                    filepath_or_buffer.seek(0)
                continue
            except Exception as e:
                raise e
