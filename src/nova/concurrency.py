from __future__ import annotations
from dataclasses import dataclass, field
import asyncio
import queue
import threading
import time
from typing import Generic, TypeVar

T = TypeVar('T')

class AtomicInt:
    def __init__(self, value: int = 0):
        self._lock = threading.Lock()
        self._value = int(value)
    def get(self) -> int:
        with self._lock: return self._value
    def set(self, value: int) -> None:
        with self._lock: self._value = int(value)
    def add(self, delta: int = 1) -> int:
        with self._lock:
            self._value += int(delta)
            return self._value
    def compare_and_swap(self, expected: int, new: int) -> bool:
        with self._lock:
            if self._value == expected:
                self._value = new
                return True
            return False

class Channel(Generic[T]):
    def __init__(self, maxsize: int = 0):
        self._q: queue.Queue[T] = queue.Queue(maxsize=maxsize)
        self._closed = False
        self._lock = threading.Lock()
    def send(self, item: T, timeout: float | None = None) -> None:
        with self._lock:
            if self._closed:
                raise RuntimeError('channel closed')
        self._q.put(item, timeout=timeout)
    def recv(self, timeout: float | None = None) -> T:
        return self._q.get(timeout=timeout)
    def close(self) -> None:
        with self._lock:
            self._closed = True
    @property
    def closed(self) -> bool:
        with self._lock:
            return self._closed

class TaskGroup:
    def __init__(self):
        self._threads: list[threading.Thread] = []
        self._errors: list[BaseException] = []
        self._lock = threading.Lock()
    def start(self, fn, *args, **kwargs):
        def run():
            try:
                fn(*args, **kwargs)
            except BaseException as e:
                with self._lock:
                    self._errors.append(e)
        t = threading.Thread(target=run)
        with self._lock:
            self._threads.append(t)
        t.start()
        return t
    def join(self, timeout: float | None = None):
        deadline = None if timeout is None else (time.monotonic() + timeout)
        for t in list(self._threads):
            if deadline is None:
                t.join()
            else:
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    remaining = 0
                t.join(timeout=remaining)
        alive = [t for t in self._threads if t.is_alive()]
        if alive:
            raise TimeoutError(f'task group join timed out with {len(alive)} running task(s)')
        if self._errors:
            raise RuntimeError(f'task group errors: {self._errors!r}')


def run_async(coro):
    """Run an async coroutine to completion (minimal async runtime hook)."""
    return asyncio.run(coro)


async def gather_async(*coros):
    return await asyncio.gather(*coros)
