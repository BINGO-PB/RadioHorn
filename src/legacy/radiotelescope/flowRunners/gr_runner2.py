import asyncio
import logging
import signal
import threading
import time
from datetime import datetime
from queue import Empty, Queue

from _archive._arquive.radiotelescope.controller.services import TCPSerialClient
from _archive._arquive.radiotelescope.handlers.fileHandler import Folder
from _archive._arquive.radiotelescope.handlers.grHandler import grHandler
from _archive._arquive.radiotelescope.utils.utils import set_bands

# Configure logging
logger = logging.getLogger(__name__)
logger.setLevel(logging.DEBUG)
timestamp = datetime.now().strftime("%Y_%m_%d_%H_%M_%S")
log_file = f"RUNNER_{timestamp}.log"
fileHandler = logging.FileHandler(log_file)
Fmt = logging.Formatter(
    "%(asctime)s %(levelname)s %(name)s %(message)s %(filename)s %(lineno)s %(funcName)s %(module)s %(relativeCreated)d %(processName)s %(threadName)s %(exc_info)s"
)
fileHandler.setFormatter(Fmt)
logger.addHandler(fileHandler)

# Global shutdown flag for graceful termination
shutdown_flag = threading.Event()


async def set_cal_mode(queue, modes):
    """
    Sends mode commands to the client queue and ensures processing.
    """
    commands = {59: "Tsky", 3: "Thot", 2: "Twarm", 1: "Tcold"}
    mode = modes[0]
    command = commands.get(mode)
    if command:
        logger.debug(f"Sending mode command: {command}")
        await queue.put(f"{command}\n")
        # Allow some time for the command to be processed
        await asyncio.sleep(2)


def flow_worker(flow, config):
    duration = config.pop("duration", 0)
    logger.info("Starting Flow.")
    logger.info("========================================")
    logger.info("Flow Parameters:")
    logger.info(f"Duration of run: {duration}")
    for key, val in config.items():
        logger.info(f"{key}: {val}")
    flow = flow(**config)
    flow.start()
    flow.wait()
    time.sleep(duration)
    flow.stop()
    flow.wait()
    return True


class GRRunner(threading.Thread):
    def __init__(self, flow, tcp_queue):
        super().__init__()
        self.flow = flow  # Instantiate the flowgraph class
        self.queue = Queue()  # Internal job queue
        self.running = False
        self.tcp_queue = tcp_queue
        self.flow_instance = None

    async def run(self):
        """
        Continuously processes jobs from the queue without stopping the flowgraph.
        """
        self.running = True
        try:
            while self.running and not shutdown_flag.is_set():
                try:
                    config = self.queue.get(timeout=1)  # Wait for a new job
                    if "modes" in config:
                        await set_cal_mode(self.tcp_queue, config["modes"])
                    await self.flow_worker(config)
                except Empty:
                    continue
        except Exception as e:
            logger.error(f"Runner encountered an error: {e}")
        finally:
            logger.info("Stopping flowgraph.")
            self.stop_flow()

    async def flow_worker(self, config):
        duration = config.pop("duration", 0)
        logger.info("Starting Flow.")
        logger.info("========================================")
        logger.info("Flow Parameters:")
        logger.info(f"Duration of run: {duration}")
        for key, val in config.items():
            logger.info(f"{key}: {val}")
        logger.info("Starting Flow.")
        self.flow_instance = self.flow(**config)
        self.flow_instance.start()
        await asyncio.sleep(duration)
        self.flow_instance.stop()
        self.flow_instance.wait()
        logger.info("Flow completed.")
        logger.info("========================================")

    def submit(self, config):
        self.queue.put(config)

    def batch_submit(self, configs):
        for config in configs:
            self.queue.put(config)

    def stop(self):
        shutdown_flag.set()
        self.stop_flow()

    def stop_flow(self):
        if self.flow_instance:
            self.flow_instance.stop()
            self.flow_instance.wait()
        logger.info("Flowgraph stopped.")


def set_jobs(n_repeat=5):
    """
    Creates a list of job configurations for the flowgraph.
    """
    bands = [[1150, 1300], [1410, 1430]]
    sample_rate = 25
    fraction = 0.8
    obs = set_bands(sample_rate, bands, fraction)
    duration = [60, 60, 60, 2 * 60 * 60]  # Duration is handled externally
    modes = ["COLD", "WARM", "HOT", "SKY"]
    MODES = {"SKY": 59, "HOT": 3, "WARM": 2, "COLD": 1}

    tasks = []
    for ii in range(n_repeat):
        for ob in obs:
            for mode, dur in zip(modes, duration, strict=False):
                tasks.append(
                    {
                        "band": ob[0],
                        "freq": ob[1] * 1e6,
                        "modes": [MODES[mode], MODES["SKY"]],
                        "duration": dur,
                    }
                )
    return tasks


async def async_client_manager(client):
    """
    Manages the async client, ensuring it runs and processes its queue.
    """
    try:
        await client.start()
    except Exception as e:
        logger.error(f"Error in async client: {e}")


def handle_shutdown(signal_received, frame):
    """
    Handles shutdown signals to terminate gracefully.
    """
    logger.info("Shutdown signal received. Cleaning up...")
    shutdown_flag.set()


def run_asyncio_loop(loop):
    """
    Starts the asyncio event loop in a separate thread.
    """
    asyncio.set_event_loop(loop)
    loop.run_forever()


async def main():
    jobs = set_jobs()
    logger.info("Initializing flow graph and jobs.")

    # Initialize flowgraph
    folder = Folder()
    filename = "./gr_flow_Uirapuru_2024.py"
    full_path = folder.data.gnuflows / f"flows/{filename}"
    flow_handler = grHandler(filename=full_path).init()
    Flow = flow_handler.get_flow().Flow

    # Initialize async TCP client
    client = TCPSerialClient(("192.168.10.20", 8770))
    client_loop = asyncio.new_event_loop()
    client_thread = threading.Thread(target=run_asyncio_loop, args=(client_loop,))
    client_thread.start()
    asyncio.run_coroutine_threadsafe(async_client_manager(client), client_loop)

    # Set up signal handling
    signal.signal(signal.SIGINT, handle_shutdown)
    signal.signal(signal.SIGTERM, handle_shutdown)

    # Start the GRRunner
    runner = GRRunner(flow=Flow, tcp_queue=client.queue)
    runner.batch_submit(jobs)
    await runner.run()

    try:
        while runner.is_alive():
            time.sleep(1)
    except KeyboardInterrupt:
        shutdown_flag.set()
    finally:
        runner.join()
        logger.info("Application has shut down.")


if __name__ == "__main__":
    asyncio.run(main())
