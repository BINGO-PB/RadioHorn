import asyncio
import logging

import aioserial

logger = logging.getLogger(__name__)

tcp_addr = ("192.168.10.20", 8760)
serial_conf = {
    "port": "/dev/ttyACM0",
    "baudrate": 9600,
    "timeout": 1,
}


class ASerialTCPServer:
    def __init__(self, tcp_addr=tcp_addr, serial_conf=serial_conf, timeout=5):
        self.tcp_addr = tcp_addr
        self.Serial = aioserial.AioSerial(**serial_conf)
        self.server = None
        self.read_timeout = timeout
        self.write_timeout = timeout
        self.is_running = True

    async def handle_client(self, reader, writer):
        """Handle communication with a connected TCP client."""
        logger.info("Client connected.")
        try:
            async def read_serial():
                """Read data from the serial port and send it to the TCP client."""
                while self.is_running:
                    try:
                        data = await self.Serial.read_until_async()
                        if data:
                            message = data.decode(errors="ignore").strip()
                            logger.debug(f"Received from serial device: {message}")
                            writer.write((message + "\n").encode())
                            await writer.drain()
                    except TimeoutError:
                        logger.debug("Serial read timed out. Continuing...")
                    except Exception as e:
                        logger.error(f"Error while reading Serial: {e}")
                        break

            async def write_serial():
                """Receive data from the TCP client and send it to the serial port."""
                while self.is_running:
                    try:
                        data = await asyncio.wait_for(reader.readuntil(b"\n"), timeout=self.write_timeout)
                        if data:
                            command = data.decode(errors="ignore").strip()
                            logger.debug(f"Received from TCP client: {command}")
                            if command == "\\exit":  # Handle termination signal
                                logger.info("Termination signal received.")
                                self.is_running = False
                                break
                            else:
                                await self.Serial.write_async((command + "\n").encode("ascii", errors="ignore"))
                    except TimeoutError:
                        logger.debug("TCP read timed out. Continuing...")
                    except Exception as e:
                        logger.error(f"Error while writing to serial: {e}")
                        break

            await asyncio.gather(read_serial(), write_serial())
        except Exception as e:
            logger.error(f"Error handling client: {e}")
        finally:
            writer.close()
            await writer.wait_closed()
            logger.info("Client connection closed.")

    async def start(self):
        """Start the Serial-to-TCP server."""
        try:
            self.server = await asyncio.start_server(self.handle_client, *self.tcp_addr)
            logger.info(f"Serial Server started on {self.tcp_addr}")
            async with self.server:
                await self.server.serve_forever()
        except asyncio.CancelledError:
            logger.info("Server shutdown requested.")
        except Exception as e:
            logger.error(f"Failed to start server: {e}")
            raise

    async def stop(self):
        """Gracefully stop the server and close the Serial connection."""
        logger.info("Stopping Serial Server...")
        self.is_running = False
        if self.server:
            self.server.close()
            await self.server.wait_closed()
        if self.Serial:
            try:
                self.Serial.close()
            except Exception as e:
                logger.warning(f"Error closing serial port: {e}")
        logger.info("Serial Server stopped.")


async def main():
    """Main entry point to run the server."""
    logging.basicConfig(level=logging.DEBUG)
    server = ASerialTCPServer(tcp_addr=tcp_addr, serial_conf=serial_conf)
    try:
        await server.start()
    except KeyboardInterrupt:
        logger.info("Interrupted by user.")
    finally:
        await server.stop()


if __name__ == "__main__":
    asyncio.run(main())
