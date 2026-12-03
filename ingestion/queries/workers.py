"""FIFO admission for bounded local query workers."""

import threading
import time
from collections import deque
from contextlib import contextmanager


class WorkerPool:
    def __init__(self, workers):
        self.available = workers
        self.queue = deque()
        self.condition = threading.Condition()

    @contextmanager
    def acquire(self, cancel, timeout):
        ticket = object()
        deadline = time.monotonic() + timeout
        with self.condition:
            self.queue.append(ticket)
            try:
                while self.queue[0] is not ticket or not self.available:
                    if cancel and cancel.is_set():
                        raise InterruptedError("cancelled")
                    remaining = deadline - time.monotonic()
                    if remaining <= 0:
                        raise TimeoutError("queue timeout")
                    self.condition.wait(min(0.1, remaining))
                self.available -= 1
            finally:
                self.queue.remove(ticket)
                self.condition.notify_all()
        try:
            yield
        finally:
            with self.condition:
                self.available += 1
                self.condition.notify_all()
