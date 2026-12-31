"""Deterministic GPU/accelerator scheduling policy (U13-4).

This is a pure planning layer: it assigns graph nodes to declared devices using
an explicit, deterministic policy and falls back to CPU when no accelerator can
accept a node. It does not execute kernels or claim real GPU performance.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Mapping

from .scheduler import schedule_graph as core_schedule_graph

FORMAT = "nova.gpu-schedule/0.1"


@dataclass(frozen=True)
class Device:
    name: str
    kind: str  # cpu|gpu|accelerator
    supported_ops: tuple[str, ...] = ()
    available: bool = True

    def validate(self) -> None:
        if not self.name or self.kind not in {"cpu", "gpu", "accelerator"}:
            raise ValueError("invalid device")
        if not isinstance(self.supported_ops, tuple):
            raise ValueError("supported_ops must be tuple")


def _normalize_devices(devices: list[Device]) -> list[Device]:
    if not devices:
        raise ValueError("at least one cpu device required")
    seen = set()
    has_cpu = False
    for d in devices:
        d.validate()
        if d.name in seen:
            raise ValueError(f"duplicate device {d.name}")
        seen.add(d.name)
        if d.kind == "cpu":
            has_cpu = True
    if not has_cpu:
        raise ValueError("cpu fallback device required")
    return sorted(devices, key=lambda d: (0 if d.kind == "cpu" else 1, d.kind, d.name))


def schedule_graph(graph: Mapping[str, Any], devices: list[Device]) -> dict[str, Any]:
    """Return a deterministic device assignment plan for a graph.

    Policy: nodes are considered in stable topological order. A node is assigned
    to the first available non-CPU device (by name) that declares support for the
    op; otherwise to the first CPU device. This is explicit and deterministic.
    """
    devs = _normalize_devices(devices)
    name = graph.get("name") or "<graph>"
    nodes = graph.get("nodes", [])
    plan = core_schedule_graph(name, nodes)
    node_map = {n["id"]: n for n in nodes if isinstance(n, dict) and "id" in n}
    assignments = []
    for node_id in plan["order"]:
        node = node_map.get(node_id, {})
        op = node.get("op")
        chosen = None
        reason = "cpu_fallback"
        for d in devs:
            if d.kind != "cpu" and d.available and op in d.supported_ops:
                chosen = d.name
                reason = "supported_op"
                break
        if chosen is None:
            for d in devs:
                if d.kind == "cpu" and d.available:
                    chosen = d.name
                    break
        assignments.append({"node": node_id, "op": op, "device": chosen, "reason": reason})
    return {
        "format": FORMAT,
        "graph": plan["graph"],
        "order": plan["order"],
        "waves": plan["waves"],
        "devices": [{"name": d.name, "kind": d.kind, "available": d.available, "supported_ops": list(d.supported_ops)} for d in devs],
        "assignments": assignments,
    }
