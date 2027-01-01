#!/usr/bin/env python3
"""Simple NOVA JSON formatter (U8-1)."""
from __future__ import annotations
import argparse, json
from pathlib import Path

def format_text(text: str) -> str:
    obj = json.loads(text)
    return json.dumps(obj, indent=2, ensure_ascii=False) + "\n"

def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("path")
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args(argv)
    p = Path(args.path)
    src = p.read_text(encoding="utf-8")
    out = format_text(src)
    if args.check:
        return 0 if out == src else 1
    p.write_text(out, encoding="utf-8")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
