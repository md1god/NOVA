#!/usr/bin/env python3
import json, sys
from nova.packages import PackageManifest, reproducible_build

def _load(path):
    m = json.load(open(path, 'r', encoding='utf-8'))
    pm = PackageManifest(m['name'], m['version'], tuple(m.get('deps', [])))
    pm.validate()
    return pm, m

def main(argv):
    if len(argv) < 2:
        print('usage: nova_pkg.py <manifest.json> [lock|build <src>...]'); return 2
    pm, m = _load(argv[1])
    cmd = argv[2] if len(argv) > 2 else 'digest'
    if cmd == 'digest':
        print(pm.digest())
    elif cmd == 'lock':
        print(json.dumps(pm.lock(), sort_keys=True))
    elif cmd == 'build':
        srcs = argv[3:] or m.get('sources', [])
        print(json.dumps(reproducible_build(pm, srcs), sort_keys=True))
    else:
        print('unknown command'); return 2
    return 0

if __name__ == '__main__':
    raise SystemExit(main(sys.argv))
