import asyncio
import sched
import threading
import time

# from radiotelescope.controller import Runner
from _archive._arquive.radiotelescope.models import Task


class Scheduler:
    def __init__(self, runner):
        self.scheduler = sched.scheduler(timefunc=time.time, delayfunc=time.sleep)
        self.runner = runner
        self._running = False
        self.lock = threading.Lock()

    def submit(self, task: Task):
        """Schedule a task with delay or absolute time, or run immediately if neither."""
        with self.lock:
            if task.delay is None:  # and task.time_ is None:
                # Run immediately
                task = asyncio.create_task(
                    self.runner.run_task(
                        task.id, task.command, *task.args, **task.kwargs
                    )
                )
                self.runner._jobs[task.task_type].append(
                    {task.id: {"task": task, "future": task}}
                )
            else:
                event = self.scheduler.enter(
                    task.delay if task.delay else task.time_ - time.time(),
                    1,
                    asyncio.create_task,
                    argument=(
                        self.runner.run_task(
                            task.id, task.command, *task.args, **task.kwargs
                        ),
                    ),
                )
                return event
            self._order_queue()

    def _order_queue(self):
        """Order tasks based on dependencies and schedule times."""
        # Sort tasks by schedule_time
        self.tasks.sort(key=lambda t: t.schedule_time or 0)

    def run(self):
        """Run the scheduler."""
        self._running = True
        threading.Thread(target=self._scheduler_loop, daemon=True).start()

    def _scheduler_loop(self):
        while self._running:
            self.scheduler.run(blocking=False)
            time.sleep(0.1)

    def stop(self):
        """Stop the scheduler."""
        self._running = False
