from __future__ import annotations
from dataclasses import dataclass

@dataclass(frozen=True)
class ExperimentSpec:
    name: str
    hypothesis: str
    dataset: str
    seed: int

    def validate(self):
        if not self.name or not self.hypothesis or not self.dataset: raise ValueError('missing field')
        if not isinstance(self.seed,int) or isinstance(self.seed,bool): raise ValueError('seed must be int')
