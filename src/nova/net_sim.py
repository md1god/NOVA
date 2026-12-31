from __future__ import annotations
from dataclasses import dataclass, field

@dataclass
class Message:
    tick: int
    sender: str
    payload: dict

class DeterministicNetwork:
    """Minimal deterministic in-process network simulation (lockstep-friendly)."""
    def __init__(self):
        self._queue: list[Message] = []
    def send(self, tick: int, sender: str, payload: dict) -> None:
        if tick < 0: raise ValueError('tick must be >= 0')
        self._queue.append(Message(tick=tick, sender=str(sender), payload=dict(payload)))
        self._queue.sort(key=lambda m: (m.tick, m.sender, str(sorted(m.payload.items()))))
    def drain(self, tick: int) -> list[Message]:
        out = [m for m in self._queue if m.tick == tick]
        self._queue = [m for m in self._queue if m.tick != tick]
        return out
    def pending(self) -> list[Message]:
        return list(self._queue)
