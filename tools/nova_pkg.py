#!/usr/bin/env python3
import json, sys
from nova.packages import PackageManifest, reproducible_build, LocalRegistry

def _load(path):
    m = json.load(open(path, 'r', encoding='utf-8'))
    pm = PackageManifest(m['name'], m['version'], tuple(m.get('deps', [])))
    pm.validate()
    return pm, m

def main(argv):
    if len(argv) < 2:
        print('usage: nova_pkg.py <manifest.json> [digest|lock|build|publish|resolve] ...'); return 2
    cmd = argv[2] if len(argv) > 2 else 'digest'
    if cmd == 'resolve':
        # resolve can work without a manifest path; allow: nova_pkg.py _ resolve --registry R --name N --version V
        reg = None; name = None; version = None
        i = 3
        while i < len(argv):
            if argv[i] == '--registry' and i+1 < len(argv): reg = argv[i+1]; i += 2
            elif argv[i] == '--name' and i+1 < len(argv): name = argv[i+1]; i += 2
            elif argv[i] == '--version' and i+1 < len(argv): version = argv[i+1]; i += 2
            else: i += 1
        if not reg or not name or not version:
            print('resolve requires --registry --name --version'); return 2
        print(json.dumps(LocalRegistry(reg).resolve(name, version), sort_keys=True))
        return 0
    pm, m = _load(argv[1])
    if cmd == 'digest':
        print(pm.digest())
    elif cmd == 'lock':
        print(json.dumps(pm.lock(), sort_keys=True))
    elif cmd == 'build':
        srcs = argv[3:] or m.get('sources', [])
        print(json.dumps(reproducible_build(pm, srcs), sort_keys=True))
    elif cmd == 'publish':
        reg = None
        i = 3
        while i < len(argv):
            if argv[i] == '--registry' and i+1 < len(argv): reg = argv[i+1]; i += 2
            else: i += 1
        if not reg:
            print('publish requires --registry'); return 2
        print(json.dumps(LocalRegistry(reg).publish(pm), sort_keys=True))
    else:
        print('unknown command'); return 2
    return 0

if __name__ == '__main__':
    raise SystemExit(main(sys.argv))
