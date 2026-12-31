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

    def remove_component(self, eid: int, name: str) -> None:
        if not isinstance(eid, int) or isinstance(eid, bool): raise TypeError('eid must be int')
        if not isinstance(name, str) or not name: raise ValueError('component name required')
        table = self.components.get(name)
        if table is None or eid not in table:
            raise KeyError((eid, name))
        del table[eid]

    def destroy_entity(self, eid: int) -> None:
        if not isinstance(eid, int) or isinstance(eid, bool): raise TypeError('eid must be int')
        if eid not in self.entities:
            raise KeyError(eid)
        for table in self.components.values():
            table.pop(eid, None)
        self.entities.remove(eid)
