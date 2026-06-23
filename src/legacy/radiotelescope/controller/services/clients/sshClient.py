import asyncio
import logging
import sys
from pathlib import Path

import asyncssh

from _archive._arquive.radiotelescope.models import MainConfig

logger = logging.getLogger(__name__)


class asyncRemoteClient:
    def __init__(
        self, config: MainConfig, target: str | None = None, port: int | None = None
    ):
        self.config = config
        self.ssh_client = None

    async def connect(self, target=None, port=None):
        if not Path(self.config.ssh_key_path).is_file():
            raise ValueError from None

        try:
            if not target:
                target = self.config.host
            if not port:
                port = self.config.port
            self.ssh_client = await asyncio.wait_for(
                asyncssh.connect(
                    target,
                    username=self.config.user,
                    password=self.config.password,
                    client_keys=[self.config.ssh_key_path],
                    port=self.config.port,
                ),
                timeout=self.config.timeout,
            )
        except asyncssh.PermissionDeniedas as e:
            if self.config.password:
                await self.deploy_ssh_key()
                return await self.connect()
            else:
                raise PermissionError from e

    async def deploy_ssh_key(self):
        """Deploys the SSH key to the remote host."""
        if not self.config.password:
            raise ValueError

        command = self.config.key_deploy_command.format(
            ssh_key=self.config.ssh_key_path,
            user=self.config.user,
            host=self.config.host,
        )
        logger.debug(f"Deploying SSH key with command: {command}")

        proc = await asyncio.create_subprocess_shell(
            command,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
            env={"SSH_ASKPASS": "ssh-askpass", "DISPLAY": ":0"},
        )

        stdout, stderr = await proc.communicate()
        if proc.returncode != 0:
            logger.error(f"SSH key deployment failed: {stderr.decode().strip()}")
            raise RuntimeError

        logger.debug(stdout.decode().strip())

    async def run(self, command: str, daemonize: bool = False):
        if daemonize:
            command += " &"

        if not self.ssh_client:
            await self.connect()

        try:
            result = await self.ssh_client.run(command, check=True)
            if daemonize:
                logger.debug(f"Daemonized command '{command}' started on remote host.")
            else:
                logger.debug(result.stdout)
                return result.stdout
        except asyncssh.ProcessError as e:
            logger.debug(f"Error executing command: {e}", file=sys.stderr)
            return None

    async def async_scp_upload(self, local_path, remote_path):
        """Uploads a file to a remote host via SCP."""
        if not self.ssh_client:
            await self.connect()
        try:
            async with self.ssh_client as conn:
                await asyncssh.scp(local_path, (conn, remote_path))
                logger.debug(f"File uploaded from {local_path} to {remote_path}")
        except asyncssh.ProcessError as e:
            logger.debug(f"Error executing command: {e}", file=sys.stderr)
            return None

    async def async_scp_download(self, remote_path, local_path):
        """Downloads a file from a remote host via SCP."""
        if not self.ssh_client:
            await self.connect()
        try:
            async with self.ssh_client as conn:
                await asyncssh.scp((conn, remote_path), local_path)
                logger.debug(f"File downloaded from {remote_path} to {local_path}")
        except asyncssh.ProcessError as e:
            logger.debug(f"Error executing command: {e}", file=sys.stderr)
            return None

    async def close(self):
        if self.ssh_client:
            self.ssh_client.close()
            await self.ssh_client.wait_closed()
            logger.debug("SSH connection closed.")
