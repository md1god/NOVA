from __future__ import annotations
from dataclasses import dataclass

@dataclass(frozen=True)
class FiniteCertificate:
    kind: str  # exhaustive|counterexample
    property_name: str
    domain_size: int
    witness: dict | None = None

    def validate(self):
        if self.kind not in ('exhaustive','counterexample'): raise ValueError('bad kind')
        if not self.property_name: raise ValueError('name required')
        if not isinstance(self.domain_size,int) or self.domain_size < 0: raise ValueError('bad domain_size')
        if self.kind=='counterexample' and self.witness is None: raise ValueError('witness required')
        if self.kind=='exhaustive' and self.witness is not None: raise ValueError('exhaustive has no witness')
