"""Structured concurrency library foundation for NOVA (U13-1).

This module provides deterministic, fail-closed host-side building blocks for
structured concurrency, bounded channels, synchronization, cancellation and
atomics. It is a Python library layer, not Core graph syntax and not a WASM or
browser runtime feature.

Semantics:
- A ``Scope`` owns every task it spawns. Leaving the scope waits for all tasks,
  cancels siblings on the first failure, and never leaves a live task behind.
- Cancellation is cooperative: tasks observe a ``CancellationToken`` at explicit
  checkpoints (``check()``, channel/semaphore waits). Python threads cannot be
  safely killed, so code that never checks the token keeps running until it
  returns and is still joined by the scope.
- ``AtomicInt`` is a bounded signed 64-bit integer with compare-and-swap and
  read-modify-write operations using the U3-2 atomic-ordering subset. These are
  host-side synchronization primitives with sequential-consistency execution in
  Python; they are not a memory-model proof for JIT/native backends.
- ``Channel`` is a bounded FIFO with blocking send/receive, non-blocking probes
  and a close protocol. Buffered items remain drainable after close; sending on
  a closed channel fails closed.
"""
from __future__ import annotations

import asyncio
import threading
import time
from dataclasses import dataclass
from typing import Any, Awaitable, Callable, Iterable, TypeVar

from .errors import ErrorCategory, ErrorCode, NovaError
from .lifetime import (
    LOAD_ORDERINGS,
    RMW_ORDERINGS,
    STORE_ORDERINGS,
    AtomicOrdering,
)

MAX_CHANNEL_CAPACITY = 65536
MAX_TASKS_PER_SCOPE = 256
MAX_SEMAPHORE_PERMITS = 1 << 30
INT64_MIN = -(1 << 63)
INT64_MAX = (1 << 63) - 1
T = TypeVar("T")


class ChannelClosedError(NovaError):
    """Raised when a channel operation cannot proceed because it is closed."""

    def __init__(self, message: str = "channel is closed") -> None:
        super().__init__(
            message,
            code=ErrorCode.PRECONDITION_FAILED,
            category=ErrorCategory.EXECUTION,
            payload={"resource": "channel"},
        )


def _validation(message: str, payload: dict[str, Any] | None = None) -> NovaError:
    return NovaError(
        message,
        code=ErrorCode.INVALID_INPUT,
        category=ErrorCategory.VALIDATION,
        payload=payload,
    )


def _cancelled(reason: str | None = None) -> NovaError:
    payload = {"reason": reason} if reason else {}
    return NovaError(
        "operation was cancelled",
        code=ErrorCode.CANCELLED,
        category=ErrorCategory.CANCELLATION,
        payload=payload,
    )


def _execution(message: str, code: str = ErrorCode.PRECONDITION_FAILED) -> NovaError:
    return NovaError(message, code=code, category=ErrorCategory.EXECUTION)


def _require_int(value: Any, name: str) -> int:
    if not isinstance(value, int) or isinstance(value, bool):
        raise _validation(f"{name} must be an integer")
    return value


def _require_timeout(timeout: float | None, name: str = "timeout") -> float | None:
    if timeout is None:
        return None
    if isinstance(timeout, bool) or not isinstance(timeout, (int, float)):
        raise _validation(f"{name} must be a non-negative number or None")
    if timeout < 0:
        raise _validation(f"{name} must be non-negative")
    return float(timeout)


class CancellationToken:
    """Cooperative cancellation token that cascades to derived child tokens."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._event = threading.Event()
        self._reason: str | None = None
        self._children: list[CancellationToken] = []

    @property
    def reason(self) -> str | None:
        return self._reason

    def is_cancelled(self) -> bool:
        return self._event.is_set()

    def cancel(self, reason: str | None = None) -> None:
        with self._lock:
            if self._event.is_set():
                return
            if reason is not None and not isinstance(reason, str):
                raise _validation("cancellation reason must be a string or None")
            self._reason = reason
            self._event.set()
            children = list(self._children)
            self._children.clear()
        for child in children:
            child.cancel(reason)

    def check(self) -> None:
        if self._event.is_set():
            raise _cancelled(self._reason)

    def wait(self, timeout: float | None = None) -> bool:
        return self._event.wait(_require_timeout(timeout))

    def derive(self) -> "CancellationToken":
        child = CancellationToken()
        with self._lock:
            if self._event.is_set():
                already = True
            else:
                already = False
                self._children.append(child)
        if already:
            child.cancel(self._reason)
        return child

    def __enter__(self) -> "CancellationToken":
        return self

    def __exit__(self, exc_type: Any, exc: Any, tb: Any) -> None:
        if exc_type is not None:
            self.cancel(str(exc) if exc is not None else None)


class AtomicInt:
    """Bounded signed integer with atomic load/store/RMW operations."""

    def __init__(
        self,
        value: int = 0,
        *,
        min_value: int = INT64_MIN,
        max_value: int = INT64_MAX,
    ) -> None:
        min_value = _require_int(min_value, "min_value")
        max_value = _require_int(max_value, "max_value")
        value = _require_int(value, "value")
        if min_value > max_value:
            raise _validation("min_value must not exceed max_value")
        if not min_value <= value <= max_value:
            raise _validation("initial value is outside the configured bounds")
        self._lock = threading.Lock()
        self._value = value
        self._min = min_value
        self._max = max_value

    @property
    def bounds(self) -> tuple[int, int]:
        return (self._min, self._max)

    def _checked(self, value: int) -> int:
        if not self._min <= value <= self._max:
            raise _execution("atomic integer overflow", ErrorCode.OVERFLOW)
        return value

    @staticmethod
    def _check_ordering(op: str, ordering: AtomicOrdering, allowed: set[AtomicOrdering]) -> AtomicOrdering:
        if not isinstance(ordering, AtomicOrdering):
            raise _validation(f"{op} ordering must be an AtomicOrdering")
        if ordering not in allowed:
            raise _validation(f"atomic {op} cannot use ordering {ordering.value}")
        return ordering

    def load(self, ordering: AtomicOrdering = AtomicOrdering.SEQ_CST) -> int:
        self._check_ordering("load", ordering, LOAD_ORDERINGS)
        with self._lock:
            return self._value

    def store(self, value: int, ordering: AtomicOrdering = AtomicOrdering.SEQ_CST) -> None:
        self._check_ordering("store", ordering, STORE_ORDERINGS)
        value = _require_int(value, "value")
        if not self._min <= value <= self._max:
            raise _validation("value is outside the configured bounds")
        with self._lock:
            self._value = value

    def exchange(self, value: int, ordering: AtomicOrdering = AtomicOrdering.SEQ_CST) -> int:
        self._check_ordering("exchange", ordering, RMW_ORDERINGS)
        value = _require_int(value, "value")
        if not self._min <= value <= self._max:
            raise _validation("value is outside the configured bounds")
        with self._lock:
            old = self._value
            self._value = value
            return old

    def compare_and_swap(
        self,
        expected: int,
        desired: int,
        ordering: AtomicOrdering = AtomicOrdering.SEQ_CST,
    ) -> tuple[bool, int]:
        self._check_ordering("compare_and_swap", ordering, RMW_ORDERINGS)
        expected = _require_int(expected, "expected")
        desired = _require_int(desired, "desired")
        if not self._min <= desired <= self._max:
            raise _validation("desired value is outside the configured bounds")
        with self._lock:
            old = self._value
            if old == expected:
                self._value = desired
                return True, old
            return False, old

    def fetch_add(self, delta: int, ordering: AtomicOrdering = AtomicOrdering.SEQ_CST) -> int:
        self._check_ordering("fetch_add", ordering, RMW_ORDERINGS)
        delta = _require_int(delta, "delta")
        with self._lock:
            new_value = self._checked(self._value + delta)
            old = self._value
            self._value = new_value
            return old


class Mutex:
    """Non-reentrant mutex with owner tracking and context-manager support."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._owner: int | None = None

    def acquire(
        self,
        *,
        blocking: bool = True,
        timeout: float | None = None,
        token: CancellationToken | None = None,
    ) -> bool:
        timeout = _require_timeout(timeout)
        if token is not None:
            token.check()
        if blocking:
            acquired = self._lock.acquire(timeout=-1 if timeout is None else timeout)
        else:
            if timeout is not None:
                raise _validation("non-blocking acquire cannot take a timeout")
            acquired = self._lock.acquire(blocking=False)
        if acquired:
            self._owner = threading.get_ident()
            if token is not None and token.is_cancelled():
                self.release()
                token.check()
        return acquired

    def release(self) -> None:
        if not self._lock.locked():
            raise _execution("cannot release an unlocked mutex")
        if self._owner != threading.get_ident():
            raise _execution("mutex can only be released by its owner")
        self._owner = None
        self._lock.release()

    def locked(self) -> bool:
        return self._lock.locked()

    def __enter__(self) -> "Mutex":
        if not self.acquire():
            raise _execution("failed to acquire mutex")
        return self

    def __exit__(self, exc_type: Any, exc: Any, tb: Any) -> None:
        self.release()


class Semaphore:
    """Bounded counting semaphore with cancellation-aware acquisition."""

    def __init__(self, permits: int) -> None:
        permits = _require_int(permits, "permits")
        if not 0 <= permits <= MAX_SEMAPHORE_PERMITS:
            raise _validation("permits is outside the supported range")
        self._max = permits
        self._available = permits
        self._condition = threading.Condition()
        self._cancelled = False

    @property
    def max_permits(self) -> int:
        return self._max

    @property
    def available(self) -> int:
        with self._condition:
            return self._available

    def acquire(
        self,
        permits: int = 1,
        *,
        timeout: float | None = None,
        token: CancellationToken | None = None,
    ) -> bool:
        permits = _require_int(permits, "permits")
        if permits <= 0 or permits > self._max:
            raise _validation("permits must be between 1 and max_permits")
        timeout = _require_timeout(timeout)
        deadline = None if timeout is None else time.monotonic() + timeout
        with self._condition:
            while self._available < permits:
                if token is not None:
                    token.check()
                if deadline is not None:
                    remaining = deadline - time.monotonic()
                    if remaining <= 0:
                        return False
                    self._condition.wait(remaining)
                else:
                    self._condition.wait(0.05)
            if token is not None:
                token.check()
            self._available -= permits
            return True

    def release(self, permits: int = 1) -> None:
        permits = _require_int(permits, "permits")
        if permits <= 0:
            raise _validation("permits must be positive")
        with self._condition:
            if self._available + permits > self._max:
                raise _execution("semaphore released more permits than configured")
            self._available += permits
            self._condition.notify_all()

    def __enter__(self) -> "Semaphore":
        if not self.acquire():
            raise _execution("failed to acquire semaphore")
        return self

    def __exit__(self, exc_type: Any, exc: Any, tb: Any) -> None:
        self.release()


class Channel:
    """Bounded FIFO channel with blocking and non-blocking operations."""

    def __init__(self, capacity: int = 1) -> None:
        capacity = _require_int(capacity, "capacity")
        if not 1 <= capacity <= MAX_CHANNEL_CAPACITY:
            raise _validation("capacity is outside the supported range")
        self._capacity = capacity
        self._items: list[Any] = []
        self._closed = False
        self._condition = threading.Condition()

    @property
    def capacity(self) -> int:
        return self._capacity

    @property
    def closed(self) -> bool:
        with self._condition:
            return self._closed

    def __len__(self) -> int:
        with self._condition:
            return len(self._items)

    def qsize(self) -> int:
        return len(self)

    def send(
        self,
        value: Any,
        *,
        timeout: float | None = None,
        token: CancellationToken | None = None,
    ) -> bool:
        timeout = _require_timeout(timeout)
        deadline = None if timeout is None else time.monotonic() + timeout
        with self._condition:
            while True:
                if self._closed:
                    raise ChannelClosedError("cannot send on a closed channel")
                if token is not None:
                    token.check()
                if len(self._items) < self._capacity:
                    self._items.append(value)
                    self._condition.notify_all()
                    return True
                if deadline is not None:
                    remaining = deadline - time.monotonic()
                    if remaining <= 0:
                        return False
                    self._condition.wait(remaining)
                else:
                    self._condition.wait(0.05)

    def try_send(self, value: Any) -> bool:
        with self._condition:
            if self._closed:
                raise ChannelClosedError("cannot send on a closed channel")
            if len(self._items) >= self._capacity:
                return False
            self._items.append(value)
            self._condition.notify_all()
            return True

    def recv(
        self,
        *,
        timeout: float | None = None,
        token: CancellationToken | None = None,
    ) -> Any:
        timeout = _require_timeout(timeout)
        deadline = None if timeout is None else time.monotonic() + timeout
        with self._condition:
            while True:
                if token is not None:
                    token.check()
                if self._items:
                    value = self._items.pop(0)
                    self._condition.notify_all()
                    return value
                if self._closed:
                    raise ChannelClosedError("receive on an empty closed channel")
                if deadline is not None:
                    remaining = deadline - time.monotonic()
                    if remaining <= 0:
                        raise TimeoutError("timed out waiting for a channel value")
                    self._condition.wait(remaining)
                else:
                    self._condition.wait(0.05)

    def try_recv(self) -> tuple[bool, Any]:
        with self._condition:
            if self._items:
                value = self._items.pop(0)
                self._condition.notify_all()
                return True, value
            return False, None

    def close(self) -> None:
        with self._condition:
            self._closed = True
            self._condition.notify_all()


@dataclass
class TaskHandle:
    """Handle for a task owned by a Scope."""

    name: str
    token: CancellationToken
    _thread: threading.Thread | None = None
    _result: Any = None
    _error: BaseException | None = None

    @property
    def done(self) -> bool:
        return self._thread is not None and not self._thread.is_alive()

    @property
    def error(self) -> BaseException | None:
        return self._error

    @property
    def result(self) -> Any:
        if not self.done:
            raise _execution("task has not completed")
        if self._error is not None:
            raise self._error
        return self._result

    def join(self, timeout: float | None = None) -> bool:
        _require_timeout(timeout)
        if self._thread is None:
            return True
        self._thread.join(timeout)
        return not self._thread.is_alive()


class Scope:
    """Structured concurrency scope that owns, cancels and joins its tasks."""

    def __init__(
        self,
        *,
        name: str = "scope",
        max_tasks: int = MAX_TASKS_PER_SCOPE,
        parent: CancellationToken | None = None,
    ) -> None:
        if not isinstance(name, str) or not name:
            raise _validation("scope name must be a non-empty string")
        max_tasks = _require_int(max_tasks, "max_tasks")
        if max_tasks <= 0:
            raise _validation("max_tasks must be positive")
        if parent is not None and not isinstance(parent, CancellationToken):
            raise _validation("parent must be a CancellationToken or None")
        self.name = name
        self._max_tasks = max_tasks
        self._token = parent.derive() if parent is not None else CancellationToken()
        self._lock = threading.Lock()
        self._tasks: list[TaskHandle] = []
        self._active = False
        self._exited = False

    @property
    def token(self) -> CancellationToken:
        return self._token

    @property
    def tasks(self) -> tuple[TaskHandle, ...]:
        with self._lock:
            return tuple(self._tasks)

    def cancel(self, reason: str | None = None) -> None:
        self._token.cancel(reason)

    def check(self) -> None:
        self._token.check()

    def _start(self, handle: TaskHandle, fn: Callable[..., Any], args: tuple[Any, ...], kwargs: dict[str, Any]) -> None:
        def runner() -> None:
            try:
                self._token.check()
                handle._result = fn(*args, **kwargs)
            except BaseException as exc:  # noqa: BLE001 - propagate to scope owner
                handle._error = exc
                self._token.cancel(f"task {handle.name} failed")
        thread = threading.Thread(target=runner, name=f"nova-{self.name}-{handle.name}", daemon=False)
        handle._thread = thread
        thread.start()

    def spawn(
        self,
        fn: Callable[..., Any],
        *args: Any,
        name: str | None = None,
        **kwargs: Any,
    ) -> TaskHandle:
        if not callable(fn):
            raise _validation("spawn requires a callable")
        with self._lock:
            if not self._active or self._exited:
                raise _execution("tasks can only be spawned inside an active scope")
            if len(self._tasks) >= self._max_tasks:
                raise _validation("scope task limit exceeded")
            task_name = name or f"task-{len(self._tasks) + 1}"
            if not isinstance(task_name, str) or not task_name:
                raise _validation("task name must be a non-empty string")
            if any(task.name == task_name for task in self._tasks):
                raise _validation(f"duplicate task name: {task_name}")
            handle = TaskHandle(name=task_name, token=self._token)
            self._tasks.append(handle)
        self._start(handle, fn, args, kwargs)
        return handle

    def join(self, timeout: float | None = None) -> bool:
        timeout = _require_timeout(timeout)
        deadline = None if timeout is None else time.monotonic() + timeout
        for handle in self.tasks:
            assert handle._thread is not None
            if deadline is None:
                handle._thread.join()
            else:
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    return not handle._thread.is_alive()
                handle._thread.join(remaining)
        return all(handle.done for handle in self.tasks)

    def __enter__(self) -> "Scope":
        with self._lock:
            if self._active:
                raise _execution("scope is already active")
            if self._exited:
                raise _execution("scope cannot be re-entered")
            self._active = True
        self._token.check()
        return self

    def __exit__(self, exc_type: Any, exc: Any, tb: Any) -> bool:
        if exc_type is not None:
            self.cancel(str(exc) if exc is not None else "scope body failed")
        # Every task is joined even when a task failed; a failing task cancels
        # its siblings through the shared token before the join loop finishes.
        self.join()
        with self._lock:
            self._active = False
            self._exited = True
        if exc_type is not None:
            return False
        errors = [handle._error for handle in self.tasks if handle._error is not None]
        if not errors:
            return False
        # Prefer the root-cause failure over sibling cancellation errors.
        for error in errors:
            if not (isinstance(error, NovaError) and error.code == ErrorCode.CANCELLED):
                raise error
        raise errors[0]


async def gather_ordered(
    awaitables: Iterable[Awaitable[T]],
    *,
    cancel_on_error: bool = True,
) -> list[T]:
    """Await all awaitables in order, cancelling siblings on first failure."""
    tasks = [asyncio.ensure_future(item) for item in awaitables]
    try:
        return list(await asyncio.gather(*tasks))
    except BaseException:
        if cancel_on_error:
            for task in tasks:
                task.cancel()
            await asyncio.gather(*tasks, return_exceptions=True)
        else:
            for task in tasks:
                if not task.done():
                    task.cancel()
            await asyncio.gather(*tasks, return_exceptions=True)
        raise


def run_async(awaitable: Awaitable[T]) -> T:
    """Run one awaitable to completion on a private event loop."""
    return asyncio.run(awaitable)


def contract_summary() -> dict[str, Any]:
    """Small machine-readable summary used by tests and evidence notes."""
    return {
        "format": "nova.concurrency-contract/0.1",
        "scope": "structured tasks with owned join and sibling cancellation",
        "cancellation": "cooperative token, parent-to-child cascade, safe checkpoints",
        "channel": {"bounded": True, "max_capacity": MAX_CHANNEL_CAPACITY, "close_drains_buffer": True},
        "synchronization": ["mutex", "semaphore"],
        "atomics": {
            "type": "bounded_int",
            "min": INT64_MIN,
            "max": INT64_MAX,
            "orderings": [ordering.value for ordering in AtomicOrdering],
        },
        "limits": [
            "Python host library layer; not Core graph syntax or a WASM/browser primitive",
            "Cancellation is cooperative; threads are joined, never killed",
            "AtomicInt uses host locking; not a JIT/native memory-model proof",
            "No distributed execution or process supervision",
        ],
    }
