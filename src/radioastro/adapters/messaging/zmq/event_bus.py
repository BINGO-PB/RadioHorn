"""Implementação ZMQ para o barramento de eventos."""

from __future__ import annotations

from zmq import Context as ZmqContext
from zmq import Socket

from radioastro.contracts.events.base import BaseEvent
from radioastro.ports.messaging.event_bus import EventBus


class ZmqEventBus(EventBus):
    """Barramento de eventos baseado em ZeroMQ."""

    def __init__(self, endpoint: str) -> None:
        self._context = ZmqContext()
        self._socket: Socket = self._context.socket(1)  # PUB
        self._socket.bind(endpoint)

    def publish(self, event: BaseEvent) -> None:
        self._socket.send_json(
            {"event_type": event.event_type, "payload": event.payload}
        )

    def subscribe(self, event_type: str, handler: callable) -> None:
        # Subscrever no padrão de eventos ZMQ não é implementado neste stub.
        ...
