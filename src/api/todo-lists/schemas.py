import datetime
from typing import Any

from pydantic import BaseModel


class GetListResponse(BaseModel):
    id: int
    name: str
    description: str
    color: str
    created_at: datetime
    updated_at: datetime
    items: dict[str, Any]
