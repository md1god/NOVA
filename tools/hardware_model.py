#!/usr/bin/env python3
"""Deterministic analytic hardware model for U17-3.

This is a transparent cost-model simulation (not RTL/silicon simulation).
It estimates relative area/power/latency/throughput/memory from workload
op counts and proposal parameters.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

# Relative cost units (abstract). Documented, not calibrated to a foundry.
OP_COST = {
    "core.const":      {"area": 0.1, "energy_nj": 0.01, "latency_ns": 0.1, "mem_bytes": 0},
    "core.input":      {"area": 0.1, "energy_nj": 0.01, "latency_ns": 0.1, "mem_bytes": 0},
    "core.i32.add.checked": {"area": 1.0, "energy_nj": 0.05, "latency_ns": 0.5, "mem_bytes": 0},
    "core.i32.mul.checked": {"area": 3.0, "energy_nj": 0.20, "latency_ns": 1.5, "mem_bytes": 0},
    "core.i32.rem.checked": {"area": 4.0, "energy_nj": 0.40, "latency_ns": 3.0, "mem_bytes": 0},
    "core.i32.div.checked": {"area": 4.0, "energy_nj": 0.40, "latency_ns": 3.0, "mem_bytes": 0},
    "core.i32.eq":     {"area": 0.5, "energy_nj": 0.02, "latency_ns": 0.2, "mem_bytes": 0},
    "core.i32.lt":     {"area": 0.5, "energy_nj": 0.02, "latency_ns": 0.2, "mem_bytes": 0},
    "core.i32.gt":     {"area": 0.5, "energy_nj": 0.02, "latency_ns": 0.2, "mem_bytes": 0},
    "core.i32.ge":     {"area": 0.5, "energy_nj": 0.02, "latency_ns": 0.2, "mem_bytes": 0},
    "core.bool.and":   {"area": 0.1, "energy_nj": 0.01, "latency_ns": 0.1, "mem_bytes": 0},
    "core.bool.or":    {"area": 0.1, "energy_nj": 0.01, "latency_ns": 0.1, "mem_bytes": 0},
    "core.bool.select":{"area": 0.2, "energy_nj": 0.01, "latency_ns": 0.1, "mem_bytes": 0},
    "core.i64.add.checked": {"area": 2.0, "energy_nj": 0.10, "latency_ns": 0.8, "mem_bytes": 0},
    "core.i64.mul.checked": {"area": 6.0, "energy_nj": 0.40, "latency_ns": 2.5, "mem_bytes": 0},
    "core.i64.div.checked": {"area": 8.0, "energy_nj": 0.80, "latency_ns": 5.0, "mem_bytes": 0},
    "core.i64.sub.checked": {"area": 2.0, "energy_nj": 0.10, "latency_ns": 0.8, "mem_bytes": 0},
    "core.i64.eq":     {"area": 1.0, "energy_nj": 0.04, "latency_ns": 0.3, "mem_bytes": 0},
    "core.i64.le":     {"area": 1.0, "energy_nj": 0.04, "latency_ns": 0.3, "mem_bytes": 0},
    "core.loop.fold":  {"area": 2.0, "energy_nj": 0.10, "latency_ns": 1.0, "mem_bytes": 0},
}
DEFAULT_COST = {"area": 1.0, "energy_nj": 0.05, "latency_ns": 0.5, "mem_bytes": 0}
NODE_STATE_BYTES = 32  # abstract per-node state footprint


def model_workload(op_counts: dict[str, int], *, node_count: int | None = None) -> dict:
    total_nodes = node_count if node_count is not None else sum(op_counts.values())
    area = 0.0
    energy = 0.0
    latency = 0.0
    for op, count in op_counts.items():
        c = OP_COST.get(op, DEFAULT_COST)
        area += c["area"] * count
        energy += c["energy_nj"] * count
        latency += c["latency_ns"] * count
    throughput = (total_nodes / (latency / 1000.0)) if latency > 0 else 0.0
    memory_bytes = total_nodes * NODE_STATE_BYTES
    return {
        "format": "nova.hardware-model/0.1",
        "model": "analytic-relative-v0",
        "total_nodes": total_nodes,
        "area_units": round(area, 4),
        "energy_nj": round(energy, 4),
        "latency_ns": round(latency, 4),
        "throughput_nodes_per_us": round(throughput, 4),
        "memory_bytes": memory_bytes,
    }


def model_from_workloads_report(report: dict) -> dict:
    op_counts = {}
    for row in report.get("op_prevalence", []):
        op = row.get("op")
        count = row.get("static_node_count", 0)
        if isinstance(op, str):
            op_counts[op] = int(count)
    total_nodes = int(report.get("summary", {}).get("total_nodes", sum(op_counts.values())))
    res = model_workload(op_counts, node_count=total_nodes)
    res["source_format"] = report.get("format")
    res["source_workloads"] = report.get("summary", {}).get("workloads_analyzed")
    return res


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--workloads-report", help="Path to U17-1 workloads report JSON")
    p.add_argument("--op-counts-json", help="JSON file with {\"op_counts\":{...},\"node_count\":N}")
    p.add_argument("--out", help="Write JSON result to file")
    args = p.parse_args(argv)
    if args.op_counts_json:
        obj = json.loads(Path(args.op_counts_json).read_text(encoding="utf-8"))
        result = model_workload(obj.get("op_counts", {}), node_count=obj.get("node_count"))
    elif args.workloads_report:
        report = json.loads(Path(args.workloads_report).read_text(encoding="utf-8"))
        result = model_from_workloads_report(report)
    else:
        raise SystemExit("--workloads-report or --op-counts-json is required")
    out = json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True)
    if args.out:
        Path(args.out).write_text(out + "\n", encoding="utf-8")
    print(out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
