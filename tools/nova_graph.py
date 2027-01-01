#!/usr/bin/env python3
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from nova.graph_view import (
    build_graph_view,
    build_module_view,
    build_source_machine_inspection,
    build_source_to_c_inspection,
)


def main(argv):
    ap = argparse.ArgumentParser(prog="nova_graph.py", description="NOVA Core Graph visualizer / source-to-machine inspection")
    ap.add_argument("file", help="NOVA module JSON file")
    ap.add_argument("--graph", default=None, help="graph name (default: module view or first graph)")
    ap.add_argument("--inspect", action="store_true", help="emit source-to-machine schedule inspection")
    ap.add_argument("--c-inspect", action="store_true", help="emit source-to-C-backend inspection")
    ap.add_argument("--out", help="output file (default stdout)")
    args = ap.parse_args(argv[1:])
    doc = json.loads(Path(args.file).read_text(encoding="utf-8"))
    if args.c_inspect:
        model = build_source_to_c_inspection(doc, args.graph)
    elif args.graph:
        graphs = {g.get("name"): g for g in doc.get("graphs", []) if isinstance(g, dict)}
        if args.graph not in graphs:
            raise SystemExit(f"unknown graph: {args.graph}")
        g = graphs[args.graph]
        model = build_source_machine_inspection(g) if args.inspect else build_graph_view(g)
    else:
        if args.inspect:
            model = {
                "format": "nova.module-source-machine-inspection/0.1",
                "module": doc.get("module"),
                "graphs": [build_source_machine_inspection(g) for g in doc.get("graphs", []) if isinstance(g, dict)],
            }
        else:
            model = build_module_view(doc)
    out = json.dumps(model, indent=2, sort_keys=True)
    if args.out:
        Path(args.out).write_text(out, encoding="utf-8")
    else:
        print(out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))