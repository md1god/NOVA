#!/usr/bin/env python3
import json, sys
from nova.packages import PackageManifest

def main(argv):
    if len(argv)<2: 
        print('usage: nova_pkg.py manifest.json'); return 2
    m=json.load(open(argv[1],'r',encoding='utf-8'))
    pm=PackageManifest(m['name'],m['version'],tuple(m.get('deps',[])))
    pm.validate(); print(pm.digest()); return 0
if __name__=='__main__': raise SystemExit(main(sys.argv))
