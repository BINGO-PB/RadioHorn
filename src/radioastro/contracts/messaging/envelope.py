from domain.shared.context.context import Context
from pydantic import BaseModel


class MessageEnvelope(BaseModel):
    topic: str

    context: Context

    payload: bytes
