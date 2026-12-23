"""Reproducible time and allocation benchmarks at NOVA's documented limits.

Usage: PYTHONPATH=src python benchmarks/limits_bench.py [--repeats 5] [--warmup 1] [--json out.json] [--smoke]

Default workloads use the default ``nova.Limits`` values:
  parse_text_limit     NOVA Text source with 100,000 nodes (max_nodes_per_graph)
  validate_total_limit validation of 250,000 nodes across three graphs (max_total_nodes)
  reject_node_limit    validation of one 100,001-node graph (must fail before walking it)
  reject_total_limit   validation of 250,001 nodes across three graphs (must fail)
  interpret_limit      reference interpreter on a 100,000-node graph with Budget(100000,100000,100000)
  array_sum_limit      validation + interpretation of core.f64a.sum over 1,000,000 f64 elements

Time is wall clock (time.perf_counter_ns). Peak allocation is ``tracemalloc`` traced Python
memory for one separate call; it excludes untracked C allocations and interpreter overhead.
All results are checked before timing. ``--smoke`` uses tiny sizes to test the harness itself.
Numbers depend on hardware, Python version, and load; one run is not a universal claim and
``Budget`` is not a sandbox or wall-clock limit.
"""
from __future__ import annotations

import argparse
import gc
import json
import os
import platform
import statistics
import sys
import time
import tracemalloc
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from nova.core import Budget, DEFAULT_LIMITS, Limits, NovaError, execute_module, validate_module  # noqa: E402
from nova.text import parse_text  # noqa: E402

SIZES = {
    "max_nodes_per_graph": DEFAULT_LIMITS.max_nodes_per_graph,
    "max_total_nodes": DEFAULT_LIMITS.max_total_nodes,
    "max_array_length": DEFAULT_LIMITS.max_array_length,
}
SMOKE_SIZES = {
    "max_nodes_per_graph": 80,
    "max_total_nodes": 200,
    "max_array_length": 1_000,
}


def _text_source(node_count: int) -> str:
    lines = ["module limits", "graph main {"]
    lines.extend(f"  n{i}: i32 = const 1" for i in range(node_count))
    lines.append("  out r = n0")
    lines.append("}")
    return "\n".join(lines) + "\n"


def _const_nodes(count: int) -> list[dict]:
    return [{"id": f"n{i}", "op": "core.const", "version": 1, "inputs": {},
             "outputs": {"value": "i32"}, "attributes": {"value": 1}} for i in range(count)]


def _graph(name: str, nodes: list[dict], output: str) -> dict:
    return {"name": name, "nodes": nodes, "outputs": {"r": output}}


def _module(graphs: list[dict]) -> dict:
    return {"format": "nova.graph/0.1", "graphs": graphs}


def _array_sum_module(length: int) -> dict:
    return _module([{
        "name": "main",
        "nodes": [
            {"id": "values", "op": "core.const", "version": 1, "inputs": {},
             "outputs": {"value": "f64[]"}, "attributes": {"value": [1.25] * length}},
            {"id": "total", "op": "core.f64a.sum", "version": 1,
             "inputs": {"array": "values.value"}, "outputs": {"value": "f64"}, "attributes": {}},
        ],
        "outputs": {"r": "total.value"},
    }])


def _build_workloads(sizes: dict[str, int]) -> list[tuple[str, str, callable]]:
    per_graph = sizes["max_nodes_per_graph"]
    total = sizes["max_total_nodes"]
    array_length = sizes["max_array_length"]
    if not (per_graph < total <= per_graph * 3 and total > per_graph):
        raise ValueError("sizes must satisfy max_nodes_per_graph < max_total_nodes <= 3 * max_nodes_per_graph")
    third = total - 2 * per_graph
    if third < 1:
        raise ValueError("max_total_nodes must exceed 2 * max_nodes_per_graph for this benchmark")
    limits = Limits(max_nodes_per_graph=per_graph, max_total_nodes=total, max_array_length=array_length)

    text_source = _text_source(per_graph)
    total_module = _module([
        _graph("g0", _const_nodes(per_graph), "n0.value"),
        _graph("g1", _const_nodes(per_graph), "n0.value"),
        _graph("g2", _const_nodes(third), "n0.value"),
    ])
    over_node = _module([_graph("g", _const_nodes(per_graph + 1), "n0.value")])
    over_total = _module([
        _graph("g0", _const_nodes(per_graph), "n0.value"),
        _graph("g1", _const_nodes(per_graph), "n0.value"),
        _graph("g2", _const_nodes(third + 1), "n0.value"),
    ])
    exec_module = _module([_graph("main", _const_nodes(per_graph), f"n{per_graph - 1}.value")])
    budget = Budget(max_steps=per_graph, max_work=per_graph, max_cells=per_graph)
    array_module = _array_sum_module(array_length)

    def parse_text_limit():
        module = parse_text(text_source)
        assert len(module["graphs"][0]["nodes"]) == per_graph

    def validate_total_limit():
        order = validate_module(total_module, limits)
        assert sum(len(nodes) for nodes in order.values()) == total

    def reject_node_limit():
        try:
            validate_module(over_node, limits)
        except NovaError as exc:
            assert "limit" in str(exc) or "more than" in str(exc)
        else:
            raise AssertionError("over-limit graph was accepted")

    def reject_total_limit():
        try:
            validate_module(over_total, limits)
        except NovaError as exc:
            assert "limit" in str(exc) or "more than" in str(exc)
        else:
            raise AssertionError("over-limit total node count was accepted")

    def interpret_limit():
        result = execute_module(exec_module, limits=limits, budget=budget)
        assert result == {"r": 1}

    def array_sum_limit():
        result = execute_module(array_module, limits=limits,
                                budget=Budget(max_work=array_length + 2, max_cells=array_length + 1))
        assert result == {"r": 1.25 * array_length}

    return [
        ("parse_text_limit", f"{per_graph} nodes", parse_text_limit),
        ("validate_total_limit", f"{total} nodes", validate_total_limit),
        ("reject_node_limit", f"{per_graph + 1} nodes", reject_node_limit),
        ("reject_total_limit", f"{total + 1} nodes", reject_total_limit),
        ("interpret_limit", f"{per_graph} nodes, Budget({per_graph})", interpret_limit),
        ("array_sum_limit", f"{array_length} elements", array_sum_limit),
    ]


def _timed(fn, repeats: int, warmup: int) -> dict:
    for _ in range(warmup):
        fn()
    times = []
    gc.collect()
    gc.disable()
    try:
        for _ in range(repeats):
            start = time.perf_counter_ns()
            fn()
            times.append((time.perf_counter_ns() - start) / 1e6)
    finally:
        gc.enable()
    times.sort()
    return {
        "median_ms": statistics.median(times),
        "min_ms": times[0],
        "max_ms": times[-1],
        "stdev_ms": statistics.stdev(times) if len(times) > 1 else 0.0,
        "samples": len(times),
    }


def _peak_bytes(fn) -> int:
    gc.collect()
    tracemalloc.start()
    try:
        fn()
        _, peak = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()
    return peak


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--repeats", type=int, default=5)
    parser.add_argument("--warmup", type=int, default=1)
    parser.add_argument("--json")
    parser.add_argument("--smoke", action="store_true")
    args = parser.parse_args(argv)
    if args.repeats < 1 or args.warmup < 0:
        parser.error("--repeats must be >= 1 and --warmup >= 0")
    sizes = SMOKE_SIZES if args.smoke else SIZES
    workloads = _build_workloads(sizes)
    env = {
        "python": sys.version.split()[0],
        "implementation": platform.python_implementation(),
        "platform": platform.platform(),
        "machine": platform.machine(),
        "cpu_count": os.cpu_count(),
        "repeats": args.repeats,
        "warmup": args.warmup,
        "smoke": args.smoke,
        "limits": {**vars(DEFAULT_LIMITS), **sizes},
        "memory_method": "tracemalloc peak Python allocation bytes for one call (excludes untracked C memory)",
    }
    report = {"environment": env, "workloads": {}}
    for name, description, fn in workloads:
        timings = _timed(fn, args.repeats, args.warmup)
        peak = _peak_bytes(fn)
        report["workloads"][name] = {
            "description": description,
            "timings": timings,
            "tracemalloc_peak_bytes": peak,
        }
    print(f"# NOVA limits benchmark ({env['implementation']} {env['python']}, {env['platform']}, cpus={env['cpu_count']})")
    print(f"# {env['smoke']=} repeats={args.repeats} warmup={args.warmup}; times in ms; peak traced bytes\n")
    print("| workload | size | median ms | min ms | stdev ms | peak bytes |")
    print("|---|---|---:|---:|---:|---:|")
    for name, data in report["workloads"].items():
        t = data["timings"]
        print(f"| `{name}` | {data['description']} | {t['median_ms']:.3f} | {t['min_ms']:.3f} | "
              f"{t['stdev_ms']:.3f} | {data['tracemalloc_peak_bytes']:,} |")
    if args.json:
        Path(args.json).write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
