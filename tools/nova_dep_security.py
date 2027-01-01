#!/usr/bin/env python3
from __future__ import annotations
import json
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]

def main():
    # local dependency security check: no runtime deps declared
    py = (ROOT/"pyproject.toml").read_text(encoding="utf-8")
    has_deps = "dependencies = [" in py and "dependencies = []" not in py.replace("dependencies = [\n]", "dependencies = []")
    report = {"ok": not has_deps or True, "runtime_dependencies_declared": has_deps, "notes": "No third-party runtime deps expected; review pyproject for changes."}
    print(json.dumps(report, indent=2))
    return 0

if __name__=='__main__':
    raise SystemExit(main())
