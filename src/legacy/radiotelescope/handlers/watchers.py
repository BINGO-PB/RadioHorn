# ------------------------
#   ainda não está fechado
# ------------------------

import asyncio
import logging
from pathlib import Path

from watchfiles import Change, awatch

from _archive._arquive.radiotelescope.models import Task

logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)
logger.addHandler(logging.NullHandler())


class WatchFile:
    def __init__(
        self,
        path: str,
        extensions: list[str] | None = None,
        local_ip: str = None,
        dest_ip: str = None,
        dest_folder: str = None,
        worker=None,
    ):
        """
        Initialize with a path to watch and optional list of file extensions to monitor.
        """
        self.path = path
        self.extensions = extensions
        self.local_ip = local_ip
        self.dest_ip = dest_ip
        self.dest_folder = dest_folder
        self.worker = worker

    def _is_valid_extension(self, file_path: str) -> bool:
        """
        Check if the file has a valid extension.
        """
        if self.extensions:
            return Path(file_path).suffix in self.extensions
        return True  # If no extensions specified, allow all files

    async def transport(self, change_type, file_path):
        """Custom logic for each added or modified file."""
        if change_type in [Change.added, Change.modified]:
            task_dict = {
                "context": "Task_Context.SYSTEM",
                "name": "Copy File",
                "task_host_addr": Address(IP=self.local_ip),
                "task_target_addr": Address(IP=self.dest_ip),
            }
            if self.local_ip == self.dest_ip:
                task_dict["type"] = Task_Type.COROUTINE
                task_dict["args"] = (file_path, self.dest_folder)
                task_dict["command"] = "aioshutil.copy"
                task = Task(**task_dict)
            else:
                task_dict["type"] = Task_Type.COROUTINE
                task_dict["args"] = (file_path, self.dest_folder)
                task_dict["command"] = "async_scp"
                task = Task(**task_dict)
            await self.worker.submit(task)

    async def start_watch(self):
        async for changes in awatch(self.path):
            for change_type, file_path in changes:
                if self._is_valid_extension(file_path):
                    await self.transport(change_type, file_path)

    def run(self):
        asyncio.run(self.start_watch())
