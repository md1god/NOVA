"""Reproducible micro-benchmark: reference interpreter vs generated Python vs hand-written Python.

Usage:  PYTHONPATH=src python benchmarks/bench.py [--repeats 21] [--warmup 3] [--json out.json]

What it measures (wall clock, time.perf_counter_ns, one call per sample, after warm-up):
  interpreter        execute_module(module)               validation + interpretation every call
  backend-compile    compile_graph(module)                validation + code generation only
  backend-run        compiled.run()                       execute already-generated code
  backend-total      compile_graph(module).run()          compile + run every call
  handwritten        equivalent hand-written Python       lower bound for this process
All results are checked for equality before any timing. Numbers depend on hardware, Python
version, and load; they say nothing about native code and are not a performance claim.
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
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from nova.core import execute_module  # noqa: E402
from nova.pybackend import compile_graph  # noqa: E402

N = 2000
I32_MIN, I32_MAX = -(2**31), 2**31 - 1


def const(node_id, value, typ="i32"):
    return {"id": node_id, "op": "core.const", "version": 1, "inputs": {}, "outputs": {"value": typ}, "attributes": {"value": value}}


def op(node_id, name, typ, **inputs):
    return {"id": node_id, "op": name, "version": 1, "inputs": {k: v + ".value" for k, v in inputs.items()},
            "outputs": {"value": typ}, "attributes": {}}


def module_of(nodes, outputs):
    return {"format": "nova.graph/0.1", "graphs": [{"name": "g", "nodes": nodes,
                                                     "outputs": {k: v + ".value" for k, v in outputs.items()}}]}


def chain():
    nodes = [const("one", 1), const("n0", 0)]
    for i in range(1, N):
        nodes.append(op(f"n{i}", "core.i32.add.checked", "i32", left=f"n{i-1}", right="one"))
    def hand():
        v = 0
        for _ in range(1, N):
            v = v + 1
            if not (I32_MIN <= v <= I32_MAX):
                raise OverflowError
        return {"r": v}
    return module_of(nodes, {"r": f"n{N-1}"}), hand


def wide():
    nodes = []
    for i in range(N):
        nodes.append(const(f"c{i}", i))
        nodes.append(op(f"m{i}", "core.i32.mul.checked", "i32", left=f"c{i}", right=f"c{i}"))
    def hand():
        last = first = None
        for i in range(N):
            m = i * i
            if not (I32_MIN <= m <= I32_MAX):
                raise OverflowError
            if i == 0:
                first = m
            last = m
        return {"a": first, "b": last}
    return module_of(nodes, {"a": "m0", "b": f"m{N-1}"}), hand


def mixed():
    nodes = [const(f"c{i}", (i * 7919) % 1000) for i in range(N)]
    for i in range(N - 1):
        nodes.append(op(f"lt{i}", "core.i32.lt", "bool", left=f"c{i}", right=f"c{i+1}"))
        nodes.append({"id": f"s{i}", "op": "core.bool.select", "version": 1,
                      "inputs": {"condition": f"lt{i}.value", "if_true": f"c{i}.value", "if_false": f"c{i+1}.value"},
                      "outputs": {"value": "i32"}, "attributes": {}})
    def hand():
        c = [(i * 7919) % 1000 for i in range(N)]
        last = None
        for i in range(N - 1):
            last = c[i] if c[i] < c[i + 1] else c[i + 1]
        return {"r": last}
    return module_of(nodes, {"r": f"s{N-2}"}), hand


def sample(fn, repeats, warmup):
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
    return {"median_ms": statistics.median(times), "min_ms": times[0], "max_ms": times[-1],
            "stdev_ms": statistics.stdev(times) if len(times) > 1 else 0.0, "samples": len(times)}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--repeats", type=int, default=21)
    parser.add_argument("--warmup", type=int, default=3)
    parser.add_argument("--json")
    args = parser.parse_args()

    env = {"python": sys.version.split()[0], "implementation": platform.python_implementation(),
           "platform": platform.platform(), "machine": platform.machine(), "cpu_count": os.cpu_count(),
           "nodes_per_graph": None, "repeats": args.repeats, "warmup": args.warmup}
    report = {"environment": env, "workloads": {}}
    for name, build in (("chain", chain), ("wide", wide), ("mixed", mixed)):
        module, hand = build()
        compiled = compile_graph(module)
        expected = execute_module(module)
        assert compiled.run() == expected == hand(), f"{name}: implementations disagree"
        nodes = len(module["graphs"][0]["nodes"])
        report["workloads"][name] = {"nodes": nodes, "result": expected, "timings": {
            "interpreter": sample(lambda: execute_module(module), args.repeats, args.warmup),
            "backend-compile": sample(lambda: compile_graph(module), args.repeats, args.warmup),
            "backend-run": sample(compiled.run, args.repeats, args.warmup),
            "backend-total": sample(lambda: compile_graph(module).run(), args.repeats, args.warmup),
            "handwritten": sample(hand, args.repeats, args.warmup),
        }}
    env["nodes_per_graph"] = {k: v["nodes"] for k, v in report["workloads"].items()}

    print(f"# NOVA micro-benchmark  ({env['implementation']} {env['python']}, {env['platform']}, cpus={env['cpu_count']})")
    print(f"# {args.repeats} samples after {args.warmup} warm-up calls; times in ms (median / min / stdev)\n")
    for name, data in report["workloads"].items():
        print(f"## {name} ({data['nodes']} nodes)")
        print("| variant | median | min | stdev |\n|---|---:|---:|---:|")
        for variant, t in data["timings"].items():
            print(f"| {variant} | {t['median_ms']:.3f} | {t['min_ms']:.3f} | {t['stdev_ms']:.3f} |")
        print()
    if args.json:
        Path(args.json).write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
