#!/usr/bin/env python3
"""Run NOVA Text test blocks (`nova test` item 2)."""
from __future__ import annotations
import argparse, json, sys
from pathlib import Path
from nova.text import parse_text, collect_tests
from nova.core import execute_module, validate_module

def run_file(path: str) -> int:
    src = Path(path).read_text(encoding="utf-8")
    tests = collect_tests(src)
    if not tests:
        print(f"no tests found in {path}")
        return 0
    module = parse_text(src)
    validate_module(module)
    failed = 0
    for t in tests:
        graph = t.get("graph") or "main"
        try:
            out = execute_module(module, graph, {}, t.get("inputs", {}))
        except Exception as e:
            print(f"FAIL {t['name']}: runtime error: {e}")
            failed += 1
            continue
        exp = t.get("expect", {})
        ok = True
        for k, v in exp.items():
            if out.get(k) != v:
                print(f"FAIL {t['name']}: {k} expected {v!r} got {out.get(k)!r}")
                ok = False
        if ok:
            print(f"ok   {t['name']}")
        else:
            failed += 1
    print(f"{len(tests)-failed}/{len(tests)} passed")
    return 1 if failed else 0

def main(argv=None):
    ap = argparse.ArgumentParser(prog="nova test")
    ap.add_argument("file")
    args = ap.parse_args(argv)
    return run_file(args.file)

if __name__ == "__main__":
    raise SystemExit(main())