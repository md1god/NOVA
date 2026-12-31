"""Rust FFI binding contract (U6-2 slice)."""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class RustBinding:
    symbol: str
    signature: str
    ownership: str  # borrowed|owned|ffi-owned
    error_mode: str  # panic-forbidden|result

    def validate(self) -> None:
        if not self.symbol or not self.signature:
            raise ValueError('symbol/signature required')
        if self.ownership not in ('borrowed', 'owned', 'ffi-owned'):
            raise ValueError('invalid ownership')
        if self.error_mode not in ('panic-forbidden', 'result'):
            raise ValueError('invalid error_mode')
