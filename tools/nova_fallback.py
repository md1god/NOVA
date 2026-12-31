#!/usr/bin/env python3
from __future__ import annotations
import argparse, json
from pathlib import Path
import sys
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'src'))
from nova.hardware_fallback import select_execution_mode

def main(argv=None):
    ap=argparse.ArgumentParser()
    ap.add_argument('--accel-available', action='store_true')
    ap.add_argument('--accel-measured', action='store_true')
    ap.add_argument('--deterministic', action='store_true')
    ap.add_argument('--json', action='store_true')
    args=ap.parse_args(argv)
    r=select_execution_mode(accel_available=args.accel_available, accel_measured=args.accel_measured, deterministic_required=args.deterministic)
    print(json.dumps(r, ensure_ascii=False))
    return 0
if __name__=='__main__': raise SystemExit(main())
