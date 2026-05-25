"""Porta de mensageria para eventos."""

from __future__ import annotations

from abc import ABC, abstractmethod

from radioastro.contracts.events.base import BaseEvent


class EventBus(ABC):
    """Interface de barramento de eventos."""

    @abstractmethod
    def publish(self, event: BaseEvent) -> None:
        """Publica um evento no barramento."""
        ...

    @abstractmethod
    def subscribe(self, event_type: str, handler: callable) -> None:
        """Registra um manipulador para um tipo de evento."""
        ...
