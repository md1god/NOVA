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
