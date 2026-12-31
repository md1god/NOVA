#!/usr/bin/env python3
from __future__ import annotations
import argparse, json, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'src'))
from nova.proof_checker import check_proof

def main(argv=None):
    ap=argparse.ArgumentParser()
    ap.add_argument('file')
    args=ap.parse_args(argv)
    obj=json.loads(Path(args.file).read_text(encoding='utf-8'))
    res = check_proof(obj['proposition'], obj.get('assumptions', {}), obj['proof'])
    print(json.dumps(res, ensure_ascii=False))
    return 0
if __name__=='__main__': raise SystemExit(main())
