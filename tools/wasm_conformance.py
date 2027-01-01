#!/usr/bin/env python3
"""Run WASM-vs-interpreter conformance fixtures (U7-1)."""
from __future__ import annotations
import json, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from nova.core import execute_module, validate_module
from nova.wasm import execute_module_wasm

FIXTURES = ROOT / "conformance" / "wasm-extension"

def main():
    fixtures = sorted(FIXTURES.glob("*.json"))
    results = []
    for f in fixtures:
        mod = json.loads(f.read_text())
        validate_module(mod)
        graph = mod["graphs"][0]["name"]
        inputs = {}
        for n in mod["graphs"][0].get("nodes", []):
            if n.get("op") == "core.input":
                attrs = n.get("attributes", {})
                if "default" in attrs:
                    inputs[n["id"]] = attrs["default"]
        ref = execute_module(mod, graph, {}, inputs)
        w = execute_module_wasm(mod, graph, {}, inputs)
        ok = ref == w
        results.append({"fixture": f.name, "ok": ok})
        if not ok:
            print(f"MISMATCH {f.name}: ref={ref} wasm={w}")
    report = {"ok": all(r["ok"] for r in results), "total": len(results), "results": results}
    print(json.dumps(report, indent=2))
    return 0 if report["ok"] else 1

if __name__ == "__main__":
    raise SystemExit(main())
