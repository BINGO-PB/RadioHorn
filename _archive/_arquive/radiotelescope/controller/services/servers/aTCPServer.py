import asyncio
import json
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class AsyncTCPServer:
    def __init__(self, host='127.0.0.1', port=8888):
        self.host = host
        self.port = port

    async def start(self):
        server = await asyncio.start_server(self.handle_client, self.host, self.port)
        logger.info(f"Server started on {self.host}:{self.port}")
        async with server:
            await server.serve_forever()

    async def handle_client(self, reader, writer):
        client_address = writer.get_extra_info('peername')
        logger.info(f"Client connected: {client_address}")

        try:
            while True:
                data = await reader.read(1024)
                if not data:
                    break

                message = json.loads(data.decode())
                logger.info(f"Received message: {message} from {client_address}")

                # Process message and generate response
                response = await self.msg_handler(message)

                # Send response
                writer.write(json.dumps(response).encode())
                await writer.drain()
        except (ConnectionResetError, asyncio.IncompleteReadError):
            logger.warning(f"Client {client_address} disconnected.")
        finally:
            writer.close()
            await writer.wait_closed()

    async def msg_handler(self, message):
        """Handle incoming messages."""
        logger.info(f"Processing message: {message}")
        # Example: Echo the message back
        return {"status": "ok", "received": message}


if __name__ == "__main__":
    server = AsyncTCPServer()
    asyncio.run(server.start())
