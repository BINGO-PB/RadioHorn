from datetime import datetime
from uuid import UUID, uuid4

from domain.shared.context.context import Context
from pydantic import BaseModel, Field


class DomainEvent(BaseModel):
    event_id: UUID = Field(default_factory=uuid4)

    timestamp: datetime = Field(default_factory=datetime.utcnow)

    context: Context

    source: str

    version: int = 1
