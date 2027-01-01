#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HARNESS = ROOT / "tools" / "scientific_oracles.py"


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Run NOVA scientific oracle benchmark harness")
    p.add_argument("--json", action="store_true")
    p.add_argument("--cross-language", action="store_true", default=True)
    p.add_argument("--no-cross-language", action="store_false", dest="cross_language")
    args = p.parse_args(argv)
    cmd = [sys.executable, str(HARNESS), "--check"]
    if args.cross_language:
        cmd.append("--cross-language")
    if args.json:
        cmd.append("--json")
    proc = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True)
    sys.stdout.write(proc.stdout)
    if proc.stderr:
        sys.stderr.write(proc.stderr)
    return proc.returncode


if __name__ == "__main__":
    raise SystemExit(main())
