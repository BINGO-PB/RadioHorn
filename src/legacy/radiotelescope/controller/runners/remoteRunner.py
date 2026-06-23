import asyncio

import serial_asyncio

from _archive._arquive.radiotelescope.controller.services.clients.sshClient import (
    asyncRemoteClient as Client,
)
from _archive._arquive.radiotelescope.models import Task


class SSHRunner:
    def __init__(self, client: Client):
        self.client = client

    async def run_ssh(self, task: Task):
        """Run a command over SSH."""
        target = task.target
        port = task.args
        command = task.command
        daemonize = task.opts == "daemon"
        async with self.client.connect(target, port) as conn:
            result = await conn.run(command, daemonize=daemonize)
            return result.stdout, result.stderr


class TCPSerialRunner:
    @staticmethod
    async def send_command(tcp_config: dict, command: str):
        """Send a TCP command and wait for a response."""
        reader, writer = await asyncio.open_connection(
            tcp_config["host"], tcp_config["port"]
        )
        writer.write(command.encode())
        await writer.drain()
        response = await reader.read(1024)
        writer.close()
        await writer.wait_closed()
        return response.decode()

    @staticmethod
    async def serial_server(addr: str, serial_port: str, baudrate: int):
        """Serial server that listens for TCP commands and sends them to the serial port."""
        reader, writer = await serial_asyncio.open_serial_connection(
            url=serial_port, baudrate=baudrate
        )

        async def handle_client(client_reader, client_writer):
            while True:
                command = await client_reader.read(1024)
                if not command:
                    break
                writer.write(command)
                await writer.drain()
                response = await reader.read(1024)
                client_writer.write(response)
                await client_writer.drain()

        server = await asyncio.start_server(handle_client, addr, 8888)
        async with server:
            await server.serve_forever()
