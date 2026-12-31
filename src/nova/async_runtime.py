"""Async/concurrency interface contracts (U5-2 slice, no scheduler)."""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class TaskSpec:
    name: str
    cancelable: bool = True

    def validate(self) -> None:
        if not self.name:
            raise ValueError('name required')


@dataclass(frozen=True)
class DbQuery:
    """Database interface contract (no driver/IO)."""
    sql: str
    params: tuple = ()
    read_only: bool = True
    timeout_ms: int = 1000

    def validate(self) -> None:
        if not isinstance(self.sql, str) or not self.sql.strip():
            raise ValueError('sql required')
        if not isinstance(self.params, tuple):
            raise ValueError('params must be tuple')
        if not isinstance(self.timeout_ms, int) or isinstance(self.timeout_ms, bool) or self.timeout_ms <= 0:
            raise ValueError('timeout_ms must be positive int')
