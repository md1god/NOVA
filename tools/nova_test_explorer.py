#!/usr/bin/env python3
"""List discovered unittest cases (U8-1 test explorer slice)."""
from __future__ import annotations
import argparse, unittest, json

def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--start", default="tests")
    ap.add_argument("--pattern", default="test_*.py")
    args = ap.parse_args(argv)
    suite = unittest.defaultTestLoader.discover(args.start, pattern=args.pattern)
    cases = []
    def walk(s):
        for t in s:
            if isinstance(t, unittest.TestSuite):
                walk(t)
            else:
                cases.append(t.id())
    walk(suite)
    print(json.dumps({"count": len(cases), "tests": cases[:200]}, indent=2))
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
