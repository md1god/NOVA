#!/usr/bin/env python3
import json, sys
from nova.ffi.codegen import FnSig, c_header
def main(argv):
    s=json.load(open(argv[1],'r',encoding='utf-8'))
    sig=FnSig(s['name'],s['ret'],tuple((a['name'],a['type']) for a in s.get('args',[])))
    print(c_header(sig))
if __name__=='__main__': main(sys.argv)
