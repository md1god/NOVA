"""Mobile integration descriptor (U9-3 scaffold)."""
from __future__ import annotations

from dataclasses import dataclass


SUPPORTED = ('android', 'ios')


@dataclass(frozen=True)
class MobileTarget:
    platform: str
    abi: str
    min_sdk: str

    def validate(self) -> None:
        if self.platform not in SUPPORTED:
            raise ValueError('unsupported mobile platform')
        if not self.abi or not self.min_sdk:
            raise ValueError('abi/min_sdk required')
