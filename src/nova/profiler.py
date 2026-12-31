from __future__ import annotations
from dataclasses import dataclass, field
import time

@dataclass
class ProfileEntry:
    name: str
    count: int = 0
    total_s: float = 0.0

class Profiler:
    def __init__(self):
        self.entries: dict[str, ProfileEntry] = {}
    def record(self, name: str, seconds: float) -> None:
        e = self.entries.setdefault(name, ProfileEntry(name=name))
        e.count += 1
        e.total_s += float(seconds)
    def measure(self, name: str):
        p = self
        class _Ctx:
            def __enter__(self):
                self.t0=time.perf_counter(); return self
            def __exit__(self, exc_type, exc, tb):
                p.record(name, time.perf_counter()-self.t0)
                return False
        return _Ctx()
    def snapshot(self) -> dict:
        return {k: {'count': v.count, 'total_s': v.total_s} for k,v in sorted(self.entries.items())}
