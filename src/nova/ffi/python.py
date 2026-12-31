"""Python binding contract (U6-3 slice)."""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class PythonBinding:
    module: str
    function: str
    signature: str
    ownership: str  # borrowed|copied
    error_mode: str  # exception

    def validate(self) -> None:
        if not self.module or not self.function or not self.signature:
            raise ValueError('module/function/signature required')
        if self.ownership not in ('borrowed', 'copied'):
            raise ValueError('invalid ownership')
        if self.error_mode != 'exception':
            raise ValueError('invalid error_mode')
