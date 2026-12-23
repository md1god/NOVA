"""Report the run-time contracts each graph declares, so a missing or empty contract is visible.

Usage: python -m nova.contracts FILE [FILE ...]

This lists declarations. It does not judge whether a contract states the right claim, and it only
detects the simplest empty contract (a literal constant), not ones such as ``x == x``.
"""
from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

from .core import NovaError, load_module, validate_module


def contract_report(module: dict[str, Any]) -> list[dict[str, Any]]:
    """One entry per graph: its requires, ensures, constant contracts, and a status."""
    validate_module(module)
    report = []
    for graph in module["graphs"]:
        ops = {node["id"]: node["op"] for node in graph["nodes"]}
        requires = list(graph.get("requires", []))
        ensures = list(graph.get("ensures", []))
        constant = [node_id for node_id in requires + ensures if ops[node_id] == "core.const"]
        if not ensures:
            status = "no-ensures"  # nothing is claimed about the result
        elif all(node_id in constant for node_id in ensures):
            status = "constant-ensures"  # every claim is a literal, so it checks nothing
        else:
            status = "has-ensures"
        report.append({"graph": graph["name"], "requires": requires, "ensures": ensures,
                       "constant": constant, "status": status})
    return report


def main(argv: list[str] | None = None) -> int:
    paths = sys.argv[1:] if argv is None else argv
    if not paths:
        print("usage: python -m nova.contracts FILE [FILE ...]", file=sys.stderr)
        return 2
    code = 0
    for path in paths:
        try:
            entries = contract_report(load_module(Path(path)))
        except (NovaError, OSError) as exc:
            print(f"{path}: NOVA error: {exc}", file=sys.stderr)
            code = 2
            continue
        for entry in entries:
            print(f"{path}: {entry['graph']}: {entry['status']} "
                  f"(requires={len(entry['requires'])}, ensures={len(entry['ensures'])}, "
                  f"constant={len(entry['constant'])})")
    return code


if __name__ == "__main__":
    raise SystemExit(main())
