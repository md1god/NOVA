#!/usr/bin/env python3
from __future__ import annotations
import argparse, json, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from nova.inspector import inspect_path


def main(argv=None):
    ap = argparse.ArgumentParser(description="Inspect NOVA receipt/proof artifact")
    ap.add_argument("path")
    args = ap.parse_args(argv)
    report = inspect_path(args.path)
    print(json.dumps(report, indent=2, ensure_ascii=False))
    return 0 if report.get("ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())
