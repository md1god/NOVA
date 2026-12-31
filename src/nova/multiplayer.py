"""Deterministic multiplayer message queue descriptor (U10-5 slice)."""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class MessageQueue:
    tick: int = 0
    messages: list[dict] = field(default_factory=list)

    def enqueue(self, sender: str, payload: dict) -> None:
        if not sender:
            raise ValueError('sender required')
        if not isinstance(payload, dict):
            raise ValueError('payload must be dict')
        self.messages.append({'tick': self.tick, 'sender': sender, 'payload': payload})

    def step(self) -> list[dict]:
        self.tick += 1
        out = [m for m in self.messages if m['tick'] == self.tick - 1]
        return sorted(out, key=lambda m: (m['tick'], m['sender']))
