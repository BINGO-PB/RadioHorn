#!/usr/bin/env python
###############################################################################
# grHandler.py
# AUTHOR: LUCIANO BAROSI
# LAST MODIFIED: 07.12.2024
# DESCRIPTION:
# LICENSE: MIT
###############################################################################

import asyncio
import logging
from asyncio import StreamReader, StreamWriter

logger = logging.getLogger(__name__)

class TCPSerialClient:
    def __init__(self, addr, queue_timeout=0.1):
        self.addr = addr
        self.queue = asyncio.Queue()
        self.reader: StreamReader | None = None
        self.writer: StreamWriter | None = None
        self._running = True
        self.queue_timeout = queue_timeout

    async def connect(self):
        try:
            self.reader, self.writer = await asyncio.open_connection(*self.addr)
            logger.info(f"Connected to TCP server at {self.addr}")
        except Exception as e:
            logger.exception(f"Error while connecting to server: {e}")
            raise

    async def send_messages(self):
        try:
            while self._running:
                try:
                    message = await asyncio.wait_for(self.queue.get(), timeout=self.queue_timeout)
                    logger.debug(f"Message retrieved from queue: {message}")
                except TimeoutError:
                    continue

                if message is None:
                    logger.info("Stopping message sender...")
                    break

                try:
                    logger.info(f"Sending to TCP server: {message}")
                    self.writer.write(message.encode())
                    await self.writer.drain()
                    logger.info("Message sent successfully.")
                except Exception as e:
                    logger.exception(f"Error while sending message: {e}")
                    break
        except asyncio.CancelledError:
            logger.info("Message sender task was cancelled.")
        finally:
            logger.info("Exiting send_messages.")

    async def receive_responses(self):
        try:
            while self._running:
                try:
                    data = await asyncio.wait_for(self.reader.readuntil(b"\n"), timeout=self.queue_timeout)
                    if not data:
                        logger.info("Connection closed by server.")
                        break
                    logger.info(f"Received from TCP server: {data.decode(errors="ignore").strip()}")
                except TimeoutError:
                    logger.debug("Waiting for server response...")
                except Exception as e:
                    logger.exception(f"Error while receiving response: {e}")
                    break
        except asyncio.CancelledError:
            logger.info("Response receiver task was cancelled.")
        finally:
            logger.info("Exiting receive_responses.")

    async def start(self):
        try:
            await self.connect()
            await asyncio.gather(
                self.send_messages(),
                self.receive_responses()
            )
        except Exception as e:
            logger.error(f"Unexpected error in client: {e}")
        finally:
            await self.shutdown()

    async def shutdown(self):
        self._running = False
        if self.writer:
            self.writer.close()
            await self.writer.wait_closed()
        logger.info("Disconnected from TCP server.")

if __name__ == "__main__":
    logging.basicConfig(level=logging.DEBUG)

    async def main():
        client = TCPSerialClient(("192.168.10.20", 8770))

        async def producer():
            await asyncio.sleep(1)
            await client.queue.put("V?\n")
            logger.debug("Added 'Hello, Server!' to queue")
            await asyncio.sleep(2)
            await client.queue.put("Another Message!")
            logger.debug("Added 'Another Message!' to queue")
            await asyncio.sleep(1)
            await client.queue.put(None)
            logger.debug("Added 'None' to queue to signal stop")

        try:
            await asyncio.gather(
                client.start(),
                producer()
            )
        except KeyboardInterrupt:
            logger.info("Interrupted by user.")
        finally:
            await client.shutdown()

    asyncio.run(main())
