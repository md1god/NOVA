"""Deterministic distributed execution planning (U13-5).

Planning-only: partitions independent graph waves across declared workers.
No network transport, no remote execution, no fault tolerance claims.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Mapping

from .scheduler import schedule_graph as core_schedule_graph

FORMAT = "nova.distributed-plan/0.1"


@dataclass(frozen=True)
class Worker:
    name: str
    available: bool = True

    def validate(self) -> None:
        if not self.name or not isinstance(self.name, str):
            raise ValueError("worker name required")


def plan_graph(graph: Mapping[str, Any], workers: list[Worker]) -> dict[str, Any]:
    if not workers:
        raise ValueError("at least one worker required")
    seen = set()
    norm = []
    for w in workers:
        w.validate()
        if w.name in seen:
            raise ValueError(f"duplicate worker {w.name}")
        seen.add(w.name)
        norm.append(w)
    norm = sorted(norm, key=lambda w: w.name)
    available = [w.name for w in norm if w.available]
    if not available:
        raise ValueError("no available workers")

    name = graph.get("name") or "<graph>"
    plan = core_schedule_graph(name, graph.get("nodes", []))
    assignments = []
    # Deterministic round-robin over available workers within each wave.
    rr = 0
    for wave_index, wave in enumerate(plan.get("waves", [])):
        for node_id in wave:
            worker = available[rr % len(available)]
            rr += 1
            assignments.append({"wave": wave_index, "node": node_id, "worker": worker})
    return {
        "format": FORMAT,
        "graph": plan["graph"],
        "order": plan["order"],
        "waves": plan["waves"],
        "workers": [{"name": w.name, "available": w.available} for w in norm],
        "assignments": assignments,
    }
