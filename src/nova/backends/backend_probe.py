"""Native backend probe descriptors (U4-1 slice)."""
from __future__ import annotations

from dataclasses import dataclass


SUPPORTED = ('llvm', 'mlir', 'cranelift')


@dataclass(frozen=True)
class BackendProbe:
    name: str
    available: bool
    version: str = ''

    def validate(self) -> None:
        if self.name not in SUPPORTED:
            raise ValueError('unsupported backend')
        if not isinstance(self.available, bool):
            raise ValueError('available must be bool')


def probe_all() -> list[BackendProbe]:
    # deterministic placeholder: no toolchain detection in this slice
    return [BackendProbe(name=n, available=False, version='') for n in SUPPORTED]
