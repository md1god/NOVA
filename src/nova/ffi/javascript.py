"""JavaScript/TypeScript binding contract (U6-4)."""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class JsBinding:
    export: str
    signature: str
    ownership: str  # copied|handle
    error_mode: str  # throw|result

    def validate(self) -> None:
        if not self.export or not self.signature:
            raise ValueError('export/signature required')
        if self.ownership not in ('copied', 'handle'):
            raise ValueError('invalid ownership')
        if self.error_mode not in ('throw', 'result'):
            raise ValueError('invalid error_mode')
