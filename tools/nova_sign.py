#!/usr/bin/env python3
import json, sys
from nova.deployment import DeployArtifact, sign_manifest

def main(argv):
    if len(argv) < 3:
        print('usage: nova_sign.py SIGNER manifest.json'); return 2
    signer=argv[1]
    data=json.load(open(argv[2],'r',encoding='utf-8'))
    arts=[DeployArtifact(**x) for x in data.get('artifacts',[])]
    print(json.dumps(sign_manifest(arts, signer), indent=2))
    return 0
if __name__=='__main__': raise SystemExit(main(sys.argv))
