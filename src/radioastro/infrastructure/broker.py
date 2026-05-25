"""Broker de eventos para orquestração de observação."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class Event:
    name: str
    payload: dict[str, Any]


class EventBroker:
    def publish(self, event: Event) -> None:
        """Publica um evento para assinantes."""
        ...

    def subscribe(self, event_name: str, handler: callable) -> None:
        """Registra um handler para um evento."""
        ...
