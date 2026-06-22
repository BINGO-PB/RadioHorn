import asyncio
import logging
from abc import ABC, abstractmethod
from typing import ClassVar

# Assuming imports for TCPSerialClient, DeviceConf, HostConf, and Task
from _archive._arquive.radiotelescope.controller.services import TCPSerialClient
from _archive._arquive.radiotelescope.models import DeviceConf, HostConf, Task

logger = logging.getLogger(__name__)


class DeviceHandler(ABC):
    def __init__(self, device: DeviceConf, host: HostConf):
        self.config = device
        self.host = host
        self.target = device.Protocols[0].addr[0]
        self.port = (
            device.Protocols[0].addr[1] if len(device.Protocols[0].addr) == 2 else None
        )
        self.protocol = device.Protocols[0].protocol
        self.driver = None
        self.task_type = None
        self.runtime_params = None
        self.conn = None
        self.localhost = None
        self.runner = None

    def check(self):
        is_available = self.test_connection()
        return is_available

    @abstractmethod
    async def test_connection(self):
        pass

    @abstractmethod
    async def start(self):
        pass

    @abstractmethod
    async def stop(self):
        pass

    def get_local_host(self, host):
        self.localhost = host
        return self

    def get_runner(self, runner):
        self.runner = runner
        return self


class Callisto(DeviceHandler):
    def __init__(self, device: DeviceConf, host: HostConf):
        super().__init__(device, host)
        self.driver = "callisto"
        self.task_type = "SSH"
        self.task = None

    def _connect(self):
        """Create a task for checking Callisto service status."""
        self.task = Task(
            sched=None,
            delay=None,
            type="ssh_process",
            ctx="radio",
            name="Callisto",
            host=self.localhost,
            target=self.host,
            command="systemctl status callisto.service",
        )

    async def test_connection(self):
        self._connect()
        if not self.task:
            logger.error("No task initialized for Callisto connection test.")
            return False
        try:
            result = await self.runner.run_task(self.task)
            logger.info("Connection test result: %s", result)
            return True
        except Exception as e:
            logger.error("Connection test failed: %s", e)
            return False

    async def start(self):
        if self.task:
            self.task = self.task.model_copy(
                update={"command": "systemctl restart callisto.service"}
            )
            await self.runner.run_task(self.task)

    async def stop(self):
        if self.task:
            self.task = self.task.model_copy(
                update={"command": "systemctl stop callisto.service"}
            )
            await self.runner.run_task(self.task)


class CalibrationUnit(DeviceHandler):
    def __init__(self, device: DeviceConf, host: HostConf):
        super().__init__(device, host)
        self.driver = "Serial"
        self.task_type = "TCP"
        self.runner = None
        self.command_queue = (
            asyncio.Queue()
        )  # Queue to ensure sequential command execution
        self.command_task = None  # Background task to process the command queue

    def _connect(self):
        """Connect to the calibration unit via TCPSerialClient."""
        self.runner = TCPSerialClient([self.target, self.port])

    async def test_connection(self):
        """Send a test command to verify the connection."""
        if not self.runner:
            self._connect()
        await self.issue_command("V?")

    async def set_runtime_params(self, params):
        """Set runtime parameters sequentially."""
        if not self.runner:
            logger.error("Runner not initialized.")
            return

        command_map = {
            "SKY": "Tsky",
            "HOT": "Thot",
            "COLD": "Tcold",
            "WARM": "Twarm",
        }
        command = command_map.get(params)
        if not command:
            logger.error(f"Invalid parameter: {params}")
            return

        await self.issue_command(command)

    async def issue_command(self, command):
        """Add a command to the queue for sequential execution."""
        if not self.command_task or self.command_task.done():
            # Start the queue processor if it's not already running
            self.command_task = asyncio.create_task(self._process_commands())

        await self.command_queue.put(command)

    async def _process_commands(self):
        """Process commands from the queue sequentially."""
        while not self.command_queue.empty():
            command = await self.command_queue.get()
            try:
                logger.info(f"Issuing command to calibration unit: {command}")
                self.runner.queue.put_nowait(command)
                # Simulate the time needed to process a command
                await asyncio.sleep(2)
            except Exception as e:
                logger.error(f"Error while issuing command '{command}': {e}")
            finally:
                self.command_queue.task_done()

    async def start(self):
        """Start the calibration unit."""
        logger.info("Calibration unit started.")

    async def stop(self):
        """Stop the calibration unit and clear the command queue."""
        logger.info("Stopping calibration unit...")
        if self.command_task:
            self.command_task.cancel()
            try:
                await self.command_task
            except asyncio.CancelledError:
                logger.info("Command processor task cancelled.")
        # Ensure the queue is cleared
        while not self.command_queue.empty():
            _ = self.command_queue.get_nowait()
            self.command_queue.task_done()
        logger.info("Calibration unit stopped.")


class Usrp(DeviceHandler):
    def __init__(self, device: DeviceConf, host: HostConf):
        super().__init__(device, host)
        self.proto = "UDP"

    async def test_connection(self):
        logger.info("Testing connection for USRP.")
        try:
            import uhd

            usrp = uhd.usrp.MultiUSRP(f"addr={self.target}")
            logger.info("USRP device connected.")
            return True
        except RuntimeError as e:
            logger.error("Could not connect to USRP device: %s", e)
            return False

    async def start(self):
        logger.info("USRP device started.")

    async def stop(self):
        logger.info("USRP device stopped.")


class DeviceFactory:
    _device_classes: ClassVar = {
        "CALLISTO": Callisto,
        "USRP": Usrp,
        "CAL_UNIT": CalibrationUnit,
    }

    @classmethod
    def create_device(cls, device: DeviceConf, host: HostConf) -> DeviceHandler:
        device_class = cls._device_classes.get(device.Type)
        if not device_class:
            raise ValueError(f"Unknown device type: {device.Type}")
        return device_class(device, host)
