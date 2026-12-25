#!/usr/bin/env python3
"""Deterministic NOVA performance baseline (S6-3).

Measures local wall-clock time for pinned workloads and reports deterministic
counters (node executions, result digest). Wall-clock timings are environment
measurements, not cross-environment proofs.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import platform
import statistics
import sys
import time
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from nova.core import execute_module  # noqa: E402
from nova.text import parse_text  # noqa: E402


def _digest(value: Any) -> str:
    payload = json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    return hashlib.sha256(payload.encode("ascii")).hexdigest()


def _case_i32_chain() -> dict[str, Any]:
    module = parse_text("""module perf_i32
graph main {
  input x: i32
  one: i32 = const 1
  two: i32 = const 2
  three: i32 = const 3
  a: i32 = core.i32.add.checked(left: x, right: one)
  b: i32 = core.i32.mul.checked(left: a, right: two)
  c: i32 = core.i32.sub.checked(left: b, right: three)
  d: i32 = core.i32.add.checked(left: c, right: a)
  e: i32 = core.i32.mul.checked(left: d, right: two)
  out result = e
}
""")
    return {"name": "i32_chain", "module": module, "graph": "main", "inputs": {"x": 7}}


def _case_loop_fold() -> dict[str, Any]:
    module = parse_text("""module perf_loop
graph step {
  input i: i32
  input acc: i32
  input limit: i32
  one: i32 = const 1
  next_i: i32 = core.i32.add.checked(left: i, right: one)
  next_acc: i32 = core.i32.add.checked(left: acc, right: next_i)
  cont: bool = core.i32.lt(left: next_i, right: limit)
  out continue = cont
  out next_i = next_i
  out next_acc = next_acc
  out next_limit = limit
}
graph main {
  input limit: i32
  zero: i32 = const 0
  r: i32 = core.loop.fold(i: zero, acc: zero, limit: limit, @body: step, @max_iters: 500, @result: acc)
  out result = r
}
""")
    return {"name": "loop_fold_sum", "module": module, "graph": "main", "inputs": {"limit": 100}}


def _case_region_if() -> dict[str, Any]:
    module = parse_text("""module perf_region
graph then_g {
  input x: i32
  one: i32 = const 1
  y: i32 = core.i32.add.checked(left: x, right: one)
  out value = y
}
graph else_g {
  input x: i32
  two: i32 = const 2
  y: i32 = core.i32.mul.checked(left: x, right: two)
  out value = y
}
graph main {
  input x: i32
  zero: i32 = const 0
  cond: bool = core.i32.gt(left: x, right: zero)
  r: i32 = core.region.if(condition: cond, x: x, @then: then_g, @else: else_g)
  out result = r
}
""")
    return {"name": "region_if", "module": module, "graph": "main", "inputs": {"x": 9}}


def _case_f64_stats() -> dict[str, Any]:
    module = parse_text("""module perf_stats
graph main {
  input xs: f64[]
  m: f64 = core.f64a.mean(array: xs)
  v: f64 = core.f64a.var.sample(array: xs)
  out mean = m
  out variance = v
}
""")
    xs = [float(i) / 10.0 for i in range(1, 101)]  # pinned 100 values
    return {"name": "f64_mean_variance", "module": module, "graph": "main", "inputs": {"xs": xs}}


def pinned_cases() -> list[dict[str, Any]]:
    return [_case_i32_chain(), _case_loop_fold(), _case_region_if(), _case_f64_stats()]


def run_case(case: dict[str, Any], iterations: int) -> dict[str, Any]:
    if iterations < 1:
        raise ValueError("iterations must be >= 1")
    module = case["module"]
    graph = case["graph"]
    inputs = case["inputs"]

    trace: list[tuple[str, str, Any]] = []
    result = execute_module(module, graph, None, dict(inputs), node_trace=trace)
    result_digest = _digest(result)
    node_count = len(trace)

    samples_ns: list[int] = []
    for _ in range(iterations):
        t0 = time.perf_counter_ns()
        got = execute_module(module, graph, None, dict(inputs))
        t1 = time.perf_counter_ns()
        if _digest(got) != result_digest:
            raise RuntimeError(f"non-deterministic result for case {case['name']}")
        samples_ns.append(t1 - t0)

    return {
        "name": case["name"],
        "graph": graph,
        "iterations": iterations,
        "inputs_digest": _digest(inputs),
        "result_digest": result_digest,
        "node_trace_count": node_count,
        "timing_ns": {
            "min": min(samples_ns),
            "max": max(samples_ns),
            "mean": statistics.mean(samples_ns),
            "median": statistics.median(samples_ns),
        },
        "samples_ns": samples_ns,
    }


def build_report(iterations: int, cases: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    selected = pinned_cases() if cases is None else cases
    results = [run_case(case, iterations) for case in selected]
    return {
        "schema": "nova.perf-baseline/0.1",
        "determinism": {
            "pinned_inputs": True,
            "pinned_workloads": True,
            "deterministic_counters": ["inputs_digest", "result_digest", "node_trace_count"],
            "timing_is_environment_measurement": True,
        },
        "environment": {
            "python_implementation": platform.python_implementation(),
            "python_version": platform.python_version(),
            "platform": platform.platform(),
            "machine": platform.machine(),
        },
        "iterations": iterations,
        "cases": results,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run deterministic NOVA perf baseline (pinned workloads).")
    parser.add_argument("--iterations", type=int, default=7, help="Timed iterations per case (default: 7)")
    parser.add_argument("--output", type=Path, help="Optional path to write JSON report")
    args = parser.parse_args(argv)

    report = build_report(args.iterations)
    text = json.dumps(report, indent=2, sort_keys=True, ensure_ascii=True)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(text + "\n", encoding="utf-8")
    print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

