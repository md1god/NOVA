"""C++ FFI binding contract (U6-2 slice)."""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class CppBinding:
    symbol: str
    signature: str
    ownership: str  # caller-owns|callee-owns|shared
    error_mode: str  # no-throw|status-code

    def validate(self) -> None:
        if not self.symbol or not self.signature:
            raise ValueError('symbol/signature required')
        if self.ownership not in ('caller-owns', 'callee-owns', 'shared'):
            raise ValueError('invalid ownership')
        if self.error_mode not in ('no-throw', 'status-code'):
            raise ValueError('invalid error_mode')
