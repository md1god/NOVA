#!/usr/bin/env python3
from __future__ import annotations
import argparse, json, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'src'))
from nova.sandbox import SandboxPolicy, run_sandboxed

def main(argv=None):
    ap=argparse.ArgumentParser()
    ap.add_argument('module')
    ap.add_argument('--graph')
    ap.add_argument('--allow', action='append', default=[])
    ap.add_argument('--json', action='store_true')
    args=ap.parse_args(argv)
    policy=SandboxPolicy(allowed_capability_kinds=frozenset(args.allow))
    res=run_sandboxed(Path(args.module), graph_name=args.graph, policy=policy)
    if args.json: print(json.dumps(res, ensure_ascii=False))
    else: print(res)
    return 0
if __name__=='__main__': raise SystemExit(main())
