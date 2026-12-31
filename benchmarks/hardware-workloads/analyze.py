#!/usr/bin/env python3
"""Analyze real NOVA workloads and report stable hot operations (U17-1).

Reads a workload manifest (JSON) and computes deterministic operation/shape
statistics from referenced NOVA graph modules (.json) and NOVA text modules
(.nova, parsed via nova.text). No execution, no fake data.
"""
from __future__ import annotations

import json
from collections import Counter
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
MANIFEST = Path(__file__).with_name("workloads.json")


def load_manifest(path: Path = MANIFEST) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def load_module(path: Path) -> dict[str, Any]:
    text = path.read_text(encoding="utf-8")
    if path.suffix == ".nova":
        from nova.text import parse_text  # type: ignore
        return parse_text(text)
    return json.loads(text)


def iter_graphs(module: dict[str, Any]):
    graphs = module.get("graphs")
    if isinstance(graphs, list):
        for g in graphs:
            if isinstance(g, dict):
                yield g
    elif isinstance(graphs, dict):
        for g in graphs.values():
            if isinstance(g, dict):
                yield g


def analyze_module(module: dict[str, Any]) -> dict[str, Any]:
    op_counts: Counter[str] = Counter()
    node_kinds: Counter[str] = Counter()
    graph_count = 0
    node_count = 0
    features: set[str] = set()
    for g in iter_graphs(module):
        graph_count += 1
        nodes = g.get("nodes")
        if not isinstance(nodes, list):
            continue
        for n in nodes:
            if not isinstance(n, dict):
                continue
            node_count += 1
            kind = n.get("kind")
            op = n.get("op")
            if isinstance(kind, str):
                node_kinds[kind] += 1
            elif isinstance(op, str):
                if op.startswith("core.loop."):
                    node_kinds["loop"] += 1
                elif op.startswith(("core.region.", "core.match.", "core.branch")):
                    node_kinds["branch"] += 1
                elif op == "core.call":
                    node_kinds["call"] += 1
                elif op in ("core.input", "core.const"):
                    node_kinds["value"] += 1
                else:
                    node_kinds["op"] += 1
            if isinstance(op, str):
                op_counts[op] += 1
                if op.startswith("core.loop."):
                    features.add("loop")
                if op.startswith(("core.region.", "core.match.", "core.branch")):
                    features.add("control_flow")
                if op == "core.call":
                    features.add("call")
                if op.startswith("core.array."):
                    features.add("array")
                if op.startswith(("core.stats.", "core.f64", "core.tensor.", "core.i64.", "core.u64.")):
                    features.add("numeric")
                if op.startswith("core.text."):
                    features.add("text")
                if op.startswith("core.memory."):
                    features.add("memory")
                if op.startswith("core.io."):
                    features.add("io")
                if op.startswith(("core.async.", "core.thread.")):
                    features.add("concurrency")
                if op.startswith("core.gpu."):
                    features.add("gpu")
                if op.startswith("core.bytes."):
                    features.add("bytes")
                if op.startswith("core.string."):
                    features.add("string")
    return {
        "graphs": graph_count,
        "nodes": node_count,
        "op_counts": op_counts,
        "node_kinds": node_kinds,
        "features": sorted(features),
    }


def analyze_workloads(manifest: dict[str, Any], root: Path = ROOT) -> dict[str, Any]:
    totals_ops: Counter[str] = Counter()
    totals_kinds: Counter[str] = Counter()
    totals_features: Counter[str] = Counter()
    op_prevalence: Counter[str] = Counter()
    per_workload = []
    missing = []
    for entry in manifest["workloads"]:
        rel = entry["path"]
        path = root / rel
        if not path.exists():
            missing.append(rel)
            continue
        module = load_module(path)
        stats = analyze_module(module)
        totals_ops.update(stats["op_counts"])
        totals_kinds.update(stats["node_kinds"])
        for op_name in stats["op_counts"]:
            op_prevalence[op_name] += 1
        for f in stats["features"]:
            totals_features[f] += 1
        per_workload.append({
            "id": entry["id"],
            "path": rel,
            "class": entry["class"],
            "graphs": stats["graphs"],
            "nodes": stats["nodes"],
            "distinct_ops": len(stats["op_counts"]),
            "features": stats["features"],
            "top_ops": stats["op_counts"].most_common(5),
        })
    hot_ops = sorted(totals_ops.keys(), key=lambda k: (-op_prevalence[k], -totals_ops[k], k))
    hot_ops = [(op, totals_ops[op], op_prevalence[op]) for op in hot_ops]
    return {
        "workload_count": len(per_workload),
        "missing": missing,
        "total_nodes": sum(w["nodes"] for w in per_workload),
        "total_graphs": sum(w["graphs"] for w in per_workload),
        "distinct_ops": len(totals_ops),
        "hot_ops": hot_ops,
        "node_kinds": totals_kinds.most_common(),
        "feature_prevalence": totals_features.most_common(),
        "per_workload": per_workload,
    }


def render_markdown(report: dict[str, Any], manifest: dict[str, Any]) -> str:
    lines = []
    lines.append("# U17-1 Hardware workload analysis")
    lines.append("")
    lines.append("Deterministic static analysis over real NOVA workloads from this repository.")
    lines.append(f"Manifest: `{manifest['name']}` ({manifest['version']}).")
    lines.append("")
    lines.append("## Summary")
    lines.append("")
    lines.append(f"- Workloads analyzed: {report['workload_count']}")
    lines.append(f"- Missing workload files: {len(report['missing'])}")
    lines.append(f"- Total graphs: {report['total_graphs']}")
    lines.append(f"- Total nodes: {report['total_nodes']}")
    lines.append(f"- Distinct op ids observed: {report['distinct_ops']}")
    lines.append("")
    lines.append("## Stable hot operations (by workload prevalence, then static count)")
    lines.append("")
    lines.append("| op | workloads | static node count |")
    lines.append("|---|---:|---:|")
    for op, count, prev in report["hot_ops"][:20]:
        lines.append(f"| `{op}` | {prev} | {count} |")
    lines.append("")
    lines.append("Note: a single large workload (e.g. `euler_primes`) can dominate raw node count; prevalence is the cross-workload stability signal.")
    lines.append("")
    lines.append("## Node kinds")
    lines.append("")
    lines.append("| kind | count |")
    lines.append("|---|---:|")
    for kind, count in report["node_kinds"]:
        lines.append(f"| `{kind}` | {count} |")
    lines.append("")
    lines.append("## Feature prevalence (workloads containing feature)")
    lines.append("")
    lines.append("| feature | workloads |")
    lines.append("|---|---:|")
    for feat, count in report["feature_prevalence"]:
        lines.append(f"| `{feat}` | {count} |")
    lines.append("")
    lines.append("## Per-workload")
    lines.append("")
    lines.append("| id | class | graphs | nodes | distinct ops | features |")
    lines.append("|---|---|---:|---:|---:|---|")
    for w in report["per_workload"]:
        feats = ", ".join(w["features"]) if w["features"] else "-"
        lines.append(f"| `{w['id']}` | {w['class']} | {w['graphs']} | {w['nodes']} | {w['distinct_ops']} | {feats} |")
    lines.append("")
    lines.append("## Notes")
    lines.append("")
    lines.append("- This is static workload analysis (op/node presence and shape), not wall-clock hardware measurement.")
    lines.append("- Workloads are real repository conformance/examples; no synthetic benchmark numbers are fabricated.")
    lines.append("- Hot ops here are stable candidates for backend/codegen optimization priority; actual hardware hotspots require runtime profiling on target hardware.")
    lines.append("")
    return "\n".join(lines)


def main() -> None:
    manifest = load_manifest()
    report = analyze_workloads(manifest)
    (Path(__file__).with_name("report.json")).write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    (Path(__file__).with_name("REPORT.md")).write_text(render_markdown(report, manifest), encoding="utf-8")
    print(json.dumps({"workload_count": report["workload_count"], "distinct_ops": report["distinct_ops"], "top": report["hot_ops"][:5]}, indent=2))


if __name__ == "__main__":
    main()

