#!/usr/bin/env python3
import json, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))

from nova.certify import certify

def main(argv):
    if len(argv) < 2:
        print('usage: nova_certify.py <spec.json>', file=sys.stderr)
        return 2
    spec = json.load(open(argv[1], 'r', encoding='utf-8'))
    out = certify(spec)
    print(json.dumps(out, sort_keys=True))
    return 0 if out.get('format') == 'nova.certificate/0.1' else 1

if __name__ == '__main__':
    raise SystemExit(main(sys.argv))
