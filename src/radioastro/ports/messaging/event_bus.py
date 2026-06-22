from typing import Protocol

from domain.shared.events.domain_event import DomainEvent


class EventBus(Protocol):
    async def publish(self, event: DomainEvent) -> None: ...

    async def subscribe(self, topic: str, callback) -> None: ...
