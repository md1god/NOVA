"""Runtime cancellation/cleanup contracts (U3-3 slice)."""
from __future__ import annotations

from dataclasses import dataclass


class CancelledError(RuntimeError):
    pass


@dataclass
class CancelToken:
    cancelled: bool = False
    reason: str = ''

    def cancel(self, reason: str = 'cancelled') -> None:
        self.cancelled = True
        self.reason = reason

    def check(self) -> None:
        if self.cancelled:
            raise CancelledError(self.reason or 'cancelled')


def run_with_cleanup(step, cleanup, *, token: CancelToken | None = None):
    """Run step then cleanup. Cleanup runs on success or error."""
    if token is not None:
        token.check()
    err = None
    result = None
    try:
        result = step()
        if token is not None:
            token.check()
        return result
    except Exception as e:
        err = e
        raise
    finally:
        cleanup(err)

class TaskGroup:
    """Minimal structured task group contract (deterministic, no scheduler)."""

    def __init__(self, *, token: CancelToken | None = None):
        self.token = token or CancelToken()
        self._closed = False
        self._tasks = []

    def add(self, name: str, fn):
        if self._closed:
            raise RuntimeError('task group closed')
        if not name:
            raise ValueError('name required')
        self._tasks.append((name, fn))

    def run_all(self):
        """Run tasks in registration order; cancel stops before next task; cleanup callers handle resources."""
        results = []
        for name, fn in self._tasks:
            self.token.check()
            results.append((name, fn()))
        self._closed = True
        return results

    def cancel(self, reason: str = 'cancelled'):
        self.token.cancel(reason)

