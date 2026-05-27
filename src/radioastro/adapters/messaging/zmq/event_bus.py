import zmq.asyncio
from ports.messaging.event_bus import EventBus


class ZMQEventBus(EventBus):
    def __init__(self):

        self.context = zmq.asyncio.Context()

    async def publish(self, event): ...

    async def subscribe(self, topic, callback): ...
