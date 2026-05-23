#!/usr/bin/env python
###############################################################################
# aSerialserver.py
# AUTHOR: LUCIANO BAROSI
# LAST MODIFIED: 07.12.2024
# DESCRIPTION:
# LICENSE: MIT
###############################################################################

import asyncio
import logging
from datetime import datetime

import aioserial

# from radiotelescope.controller.logger import Logger
# from radiotelescope.handlers.fileHandler import Folder
# from radiotelescope.models import MainConfig

logger = logging.getLogger(__name__)
logger.setLevel(logging.DEBUG)

# folder = Folder(__name__)


tcp_addr = ("0.0.0.0", 8770)
serial_conf = {
    "port": "/dev/ttyACM0",
    "baudrate": 9600,
    "timeout": 1,
}


def _start_local_logger(config_file=None):
    """
    Inicializa o logger localmente.
    """
    timestamp = datetime.now().strftime('%Y_%m_%d_%H_%M_%S')
    log_file = f"SerialServer_Raspberry_{timestamp}.log"
    logging.basicConfig(
            level=logging.INFO,
            format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
            handlers=[logging.FileHandler(log_file), logging.StreamHandler()],
        )
    return logger




class ASerialTCPServer:
    def __init__(self, tcp_addr=tcp_addr, serial_conf=serial_conf, timeout=15):
        self.tcp_addr = tcp_addr
        self.Serial = aioserial.AioSerial(**serial_conf)
        self.server = None
        self.read_timeout = timeout
        self.write_timeout = timeout
        self.is_running = True

    async def handle_client(self, reader, writer):
        logger.info("Client connected.")
        try:
            async def read_serial():
                while self.is_running:
                    try:
                        data = await self.Serial.read_until_async()
                        if data:
                            message = data.decode(errors="ignore").strip()
                            logger.debug(f"Received from serial device: {message}")
                            writer.write((message + "\n").encode())
                            await writer.drain()
                    except TimeoutError:
                        pass
                    except Exception as e:
                        logger.error(f"Error while reading Serial: {e}")
                        break

            async def write_serial():
                while self.is_running:
                    try:
                        data = await asyncio.wait_for(reader.readuntil(b"\n"), timeout=self.write_timeout)
                        if data:
                            command = data.decode(errors="ignore").strip()
                            logger.debug(f"Received from TCP client: {command}")
                            if command == "\\exit":  # Handle termination signal
                                logger.info("Termination signal received. Shuting server down.")
                                self.is_running = False
                                break
                            else:
                                await self.Serial.write_async((command + "\n").encode("ascii", errors="ignore"))
                    except TimeoutError:
                        pass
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
    logger = _start_local_logger()


    server = ASerialTCPServer(tcp_addr=tcp_addr, serial_conf=serial_conf)
    try:
        await server.start()
    except KeyboardInterrupt:
        logger.info("Interrupted by user.")
    finally:
        await server.stop()

if __name__ == "__main__":
    asyncio.run(main())
