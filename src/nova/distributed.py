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

# ---- U13-5 local subprocess worker dispatcher (added) ----
import json as _json, os as _os, subprocess as _subprocess, sys as _sys, tempfile as _tempfile
from pathlib import Path as _Path
from nova.core import execute_module as _execute_module, validate_module as _validate_module

@dataclass(frozen=True)
class WorkerResult:
    worker: str
    outputs: dict[str, Any]

def _worker_code() -> str:
    return r"""
import json, sys
from nova.core import execute_module
payload = json.loads(sys.stdin.read())
mod = payload["module"]
graph = payload["graph"]
inputs = payload.get("inputs", {})
out = execute_module(mod, graph, {}, inputs)
print(json.dumps(out))
"""

def run_local_workers(module: dict[str, Any], graph: str, jobs: list[dict[str, Any]], *, max_workers: int = 2) -> list[WorkerResult]:
    _validate_module(module)
    if max_workers <= 0:
        raise ValueError("max_workers must be > 0")
    results: list[WorkerResult] = []
    for i, inputs in enumerate(jobs):
        payload = {"module": module, "graph": graph, "inputs": inputs}
        proc = _subprocess.run([_sys.executable, "-c", _worker_code()], input=_json.dumps(payload), text=True, capture_output=True, env={**_os.environ, "PYTHONPATH": str(_Path(__file__).resolve().parents[1])})
        if proc.returncode != 0:
            raise RuntimeError(f"worker {i} failed: {proc.stderr.strip()}")
        out = _json.loads(proc.stdout.strip() or "{}")
        results.append(WorkerResult(worker=f"local-{i%max_workers}", outputs=out))
    return results
