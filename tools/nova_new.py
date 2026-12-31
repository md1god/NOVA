#!/usr/bin/env python3
import json, sys
from pathlib import Path

def create_project(root: str, name: str):
    p=Path(root)/name
    p.mkdir(parents=True, exist_ok=False)
    (p/'nova.project.json').write_text(json.dumps({'name':name,'version':'0.1.0','entry':'main.nova'},indent=2), encoding='utf-8')
    (p/'main.nova').write_text('module main\n\ngraph main {\n  x: i32 = const 1\n  out x = x\n}\n', encoding='utf-8')
    return p
if __name__=='__main__':
    if len(sys.argv)<3: print('usage: nova_new.py ROOT NAME'); raise SystemExit(2)
    print(create_project(sys.argv[1], sys.argv[2]))
