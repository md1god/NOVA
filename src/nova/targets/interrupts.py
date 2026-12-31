"""Embedded interrupt descriptor contracts (U16-2 slice)."""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class InterruptVector:
    number: int
    name: str
    handler: str

    def validate(self) -> None:
        if not isinstance(self.number, int) or isinstance(self.number, bool) or not (0 <= self.number <= 255):
            raise ValueError('vector number must be 0..255')
        if not self.name or not self.handler:
            raise ValueError('name and handler required')


def validate_table(vectors: list[InterruptVector]) -> None:
    seen = set()
    for v in vectors:
        v.validate()
        if v.number in seen:
            raise ValueError('duplicate vector number')
        seen.add(v.number)
