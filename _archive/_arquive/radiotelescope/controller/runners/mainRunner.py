import asyncio
import logging
import threading
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from functools import wraps
from multiprocessing import Process

from _archive._arquive.radiotelescope.controller.runners.remoteRunner import SSHRunner
from _archive._arquive.radiotelescope.models import Task
from _archive._arquive.radiotelescope.models.hostsModels import TasksEnum as TaskType

from .systemRunner import SubprocessRunner
from .taskScheduler import Scheduler


# Defina o decorador asyncify
def asyncify(func):
    @wraps(func)
    async def async_wrapper(*args, **kwargs):
        loop = asyncio.get_event_loop()
        return await loop.run_in_executor(None, func, *args, **kwargs)

    return async_wrapper


logger = logging.getLogger(__name__)


class Runner:
    def __init__(self, max_threads=5, max_processes=2, client=None):
        self.client = client
        self.scheduler = Scheduler(self)
        self.default_runner = ThreadPoolExecutor(max_threads)
        self.process_runner = ProcessPoolExecutor(max_processes)
        self._running = False
        self._lock = threading.Lock()
        self._jobs = defaultdict(list)

    async def run_task(self, task: Task):
        """Dispatch task execution based on type."""
        task_type = task.type
        if task.ctx == "SYSTEM":
            if task_type == TaskType.CALLABLE:
                future = self.default_runner.submit(
                    task.command, *task.args, **task.kwargs
                )
                self._jobs[task_type].append(
                    {task.id: {"task": task, "future": future}}
                )
            elif task_type == TaskType.SUBPROCESS:
                future = await SubprocessRunner.run_subprocess(
                    task.command, *task.args, **task.kwargs
                )
                self._jobs[task_type].append(
                    {task.id: {"task": task, "future": future}}
                )
            elif task_type == TaskType.SSH_PROCESS:
                future = await SSHRunner(self.client).run_ssh(task)
                self._jobs[task_type].append(
                    {task.id: {"task": task, "future": future}}
                )
            elif task_type == TaskType.CONCURRENT_PROCESS:
                future = self.process_runner.submit(
                    task.command, *task.args, **task.kwargs
                )
                self._jobs[task_type].append(
                    {task.id: {"task": task, "future": future}}
                )
            elif task_type == TaskType.DAEMON:
                p = Process(
                    target=task.command, args=task.args, kwargs=task.kwargs, daemon=True
                )
                p.start()
                self._jobs[task_type].append({task.id: {"task": task, "process": p}})
            elif task_type == TaskType.COROUTINE:
                future = asyncio.create_task(task.command(*task.args, **task.kwargs))
                self._jobs[task_type].append(
                    {task.id: {"task": task, "future": future}}
                )
            else:
                logger.exception(f"Unknown task type: {task_type}")
                raise ValueError
        else:
            logger.debug(
                "Only handles SYSTEM tasks for now. Submitted task will be ignored."
            )

    def config(self):
        # Após primeiras inicializações, configura as tasks que precisam de servidores.
        pass

    def start(self):
        """Start the scheduler in a thread."""
        self.scheduler.run()

    def stop(self):
        """Stop all runners and the scheduler."""
        self.scheduler.stop()
        self.default_runner.shutdown(wait=False)
        self.process_runner.shutdown(wait=False)

        for job_type, jobs in self._jobs.items():
            for job in jobs:
                if job_type == TaskType.DAEMON:
                    job["process"].terminate()
                elif "future" in job:
                    job["future"].cancel()
