from pydantic import BaseModel
from datetime import datetime
from typing import Any, Dict, Optional


class SourceResponse(BaseModel):
    """
    Модель ответа для списка источников.
    """

    id: str
    original_filename: str
    table_name_in_db: str
    source_type: str
    status: str  # 'PENDING', 'READY', 'ERROR'
    description: Optional[str] = None
    created_at: datetime
    semantic_schema: Optional[Dict[str, Any]] = None
    error_message: Optional[str] = None  # Если статус ERROR

    class Config:
        from_attributes = True
