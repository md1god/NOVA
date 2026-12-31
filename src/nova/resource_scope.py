"""Execution-scope ownership of host resources (S2-1).

A ``ResourceScope`` owns anything with ``close()`` or ``release()`` (capability handles, files,
sockets, devices, host buffers) and releases it in reverse acquisition order when the scope ends:
on success, on error, on cancellation and on interrupts. It cannot run if the process is killed.
"""
from __future__ import annotations

import os
import tempfile
from pathlib import Path
from typing import Any, BinaryIO, Iterable

from .errors import ErrorCategory, ErrorCode, NovaError

MAX_BUFFER_BYTES = 64 * 1024 * 1024


def _invalid(message: str) -> NovaError:
    return NovaError(message, code=ErrorCode.INVALID_INPUT, category=ErrorCategory.VALIDATION)


class HostBuffer:
    """A fixed-size host buffer whose contents are zeroed on release."""

    def __init__(self, size: int) -> None:
        if type(size) is not int or not 0 <= size <= MAX_BUFFER_BYTES:
            raise _invalid(f"buffer size must be an integer from 0 to {MAX_BUFFER_BYTES}.")
        self.data = bytearray(size)
        self.released = False

    def release(self) -> None:
        if not self.released:
            self.data[:] = bytes(len(self.data))
            self.released = True


class ResourceScope:
    """Context manager owning resources for one execution.

    Every release is attempted. An error from the body wins over cleanup errors, which are kept in
    ``errors``; without a body error the first cleanup error is raised. A failed release stays owned
    so that ``close()`` can retry it.
    """

    def __init__(self) -> None:
        self._owned: list[Any] = []
        self._closed = False
        self.errors: list[Exception] = []

    def own(self, resource: Any) -> Any:
        if _cleanup_of(resource) is None:
            raise _invalid(f"{type(resource).__name__} has no close() or release().")
        if self._closed:  # never leak a resource handed to a finished scope
            _cleanup_of(resource)()
            raise _invalid("the resource scope is already closed.")
        self._owned.append(resource)
        return resource

    def open_file(self, path: str | os.PathLike[str]) -> BinaryIO:
        return self.own(open(path, "rb"))

    def buffer(self, size: int) -> HostBuffer:
        return self.own(HostBuffer(size))

    def close(self) -> None:
        self._closed = True
        self.errors = []
        remaining: list[Any] = []
        pending, self._owned = self._owned, []
        for resource in reversed(pending):
            try:
                _cleanup_of(resource)()
            except Exception as exc:  # noqa: BLE001 - cleanup must attempt every resource
                self.errors.append(exc)
                remaining.append(resource)
        self._owned = list(reversed(remaining))
        if self.errors:
            raise self.errors[0]

    def __enter__(self) -> "ResourceScope":
        return self

    def __exit__(self, exc_type: Any, exc: Any, tb: Any) -> None:
        try:
            self.close()
        except Exception:
            if exc_type is None:
                raise


def _cleanup_of(resource: Any) -> Any:
    for name in ("close", "release"):
        method = getattr(resource, name, None)
        if callable(method):
            return method
    return None


def atomic_write(path: str | os.PathLike[str], data: bytes | Iterable[bytes]) -> None:
    """Replace ``path`` with ``data`` completely or not at all; no temporary file is left behind."""
    target = Path(path)
    descriptor, temporary = tempfile.mkstemp(prefix=f".{target.name}.", dir=target.parent)
    try:
        with os.fdopen(descriptor, "wb") as stream:
            for chunk in ((data,) if isinstance(data, (bytes, bytearray)) else data):
                stream.write(chunk)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, target)
    except BaseException:
        Path(temporary).unlink(missing_ok=True)
        raise
