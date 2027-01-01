"""Local distributed/remote-worker style execution dispatcher (U13-5).

Runs NOVA graph jobs in separate local worker processes (no network).
This is a real execution path for semantics-safe pure graphs.
"""
from __future__ import annotations

import json, os, subprocess, sys, tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from nova.core import execute_module, validate_module


@dataclass(frozen=True)
class WorkerResult:
    worker: str
    outputs: dict[str, Any]


def _worker_code() -> str:
    return r'''
import json, sys
from nova.core import execute_module
payload = json.loads(sys.stdin.read())
mod = payload["module"]
graph = payload["graph"]
inputs = payload.get("inputs", {})
out = execute_module(mod, graph, {}, inputs)
print(json.dumps(out))
'''


def run_local_workers(module: dict[str, Any], graph: str, jobs: list[dict[str, Any]], *, max_workers: int = 2) -> list[WorkerResult]:
    validate_module(module)
    if max_workers <= 0:
        raise ValueError("max_workers must be > 0")
    results: list[WorkerResult] = []
    # simple deterministic sequential dispatch to local subprocess workers (no network)
    for i, inputs in enumerate(jobs):
        payload = {"module": module, "graph": graph, "inputs": inputs}
        proc = subprocess.run([sys.executable, "-c", _worker_code()], input=json.dumps(payload), text=True, capture_output=True, env={**os.environ, "PYTHONPATH": str(Path(__file__).resolve().parents[1])})
        if proc.returncode != 0:
            raise RuntimeError(f"worker {i} failed: {proc.stderr.strip()}")
        out = json.loads(proc.stdout.strip() or "{}")
        results.append(WorkerResult(worker=f"local-{i%max_workers}", outputs=out))
    return results
