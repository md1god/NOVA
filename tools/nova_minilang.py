#!/usr/bin/env python3
from __future__ import annotations
import argparse, json, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'src'))
from nova.minilang import compile_expression_program
from nova.core import execute_module

def main(argv=None):
    ap=argparse.ArgumentParser()
    ap.add_argument('file')
    ap.add_argument('--run', action='store_true')
    ap.add_argument('--json', action='store_true')
    args=ap.parse_args(argv)
    src=Path(args.file).read_text(encoding='utf-8')
    mod=compile_expression_program(src)
    if args.run:
        out=execute_module(mod)
        print(json.dumps(out, ensure_ascii=False) if args.json else out)
    else:
        print(json.dumps(mod, ensure_ascii=False, indent=2))
    return 0
if __name__=='__main__': raise SystemExit(main())
