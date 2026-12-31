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
