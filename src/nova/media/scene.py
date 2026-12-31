from __future__ import annotations
from dataclasses import dataclass, field

@dataclass
class SceneNode:
    name: str
    children: list['SceneNode'] = field(default_factory=list)
    props: dict = field(default_factory=dict)
    def add(self, child: 'SceneNode') -> 'SceneNode':
        self.children.append(child); return child
    def find(self, name: str):
        if self.name == name: return self
        for c in self.children:
            r=c.find(name)
            if r is not None: return r
        return None
