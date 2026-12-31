"""Minimal deterministic ECS store (U10-5 slice)."""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class World:
    _next: int = 1
    entities: list[int] = field(default_factory=list)
    components: dict[str, dict[int, object]] = field(default_factory=dict)

    def create_entity(self) -> int:
        eid = self._next
        self._next += 1
        self.entities.append(eid)
        return eid

    def add_component(self, eid: int, name: str, value: object) -> None:
        if eid not in self.entities:
            raise ValueError('unknown entity')
        if not name:
            raise ValueError('component name required')
        self.components.setdefault(name, {})[eid] = value

    def get_component(self, eid: int, name: str):
        return self.components.get(name, {}).get(eid)

    def query(self, name: str) -> list[tuple[int, object]]:
        table = self.components.get(name, {})
        return [(eid, table[eid]) for eid in sorted(table.keys())]
