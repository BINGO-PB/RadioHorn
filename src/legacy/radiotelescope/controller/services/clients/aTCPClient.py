import asyncio
import json
import logging
from asyncio import StreamReader, StreamWriter

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class AsyncTCPClient:
    """
    A more advanced TCP client that handles JSON-based communication.
    """
    def __init__(self, host: str = "127.0.0.1", port: int = 8888):
        self.host = host
        self.port = port
        self.queue = asyncio.Queue()
        self.reader: StreamReader | None = None
        self.writer: StreamWriter | None = None
        self._run = True

    async def connect(self):
        """
        Establish a TCP connection to the server.
        """
        try:
            self.reader, self.writer = await asyncio.open_connection(self.host, self.port)
            logger.info(f"Connected to server at {self.host}:{self.port}")
        except Exception:
            logger.exception(f"Failed to connect to {self.host}:{self.port}")
            raise

    async def disconnect(self):
        """
        Disconnect from the server gracefully.
        """
        logger.info("Disconnecting from server...")
        if self.writer:
            self.writer.close()
            await self.writer.wait_closed()

    async def submit(self, message: dict):
        """
        Add a JSON-serializable message to the outgoing queue.
        """
        await self.queue.put(message)

    async def send_and_receive(self):
        """
        Send messages from the queue and process server responses.
        """
        try:
            while self._run:
                message = await self.queue.get()
                if message is None:  # Stop signal
                    logger.info("Stopping communication...")
                    break

                # Send message
                self.writer.write(json.dumps(message).encode())
                await self.writer.drain()
                logger.info(f"Sent: {message}")

                # Receive response
                data = await self.reader.read(1024)
                if not data:  # Server closed the connection
                    logger.warning("Server closed the connection.")
                    break
                response = json.loads(data.decode())
                logger.info(f"Received: {response}")
        except Exception:
            logger.exception("Error in communication")

    async def run(self):
        """
        Main entry point to start the client.
        """
        await self.connect()
        try:
            await self.send_and_receive()
        finally:
            await self.disconnect()
