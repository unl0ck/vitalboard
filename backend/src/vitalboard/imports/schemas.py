from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict


class ImportOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    filename: str
    size: int
    status: str
    progress: int
    result: dict[str, Any]
    error: str | None
    created_at: datetime
    finished_at: datetime | None
