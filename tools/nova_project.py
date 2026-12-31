#!/usr/bin/env python3
import json
from pathlib import Path

def load_project(path: str):
    p=Path(path)
    m=json.loads((p/'nova.project.json').read_text(encoding='utf-8'))
    if not m.get('name') or not m.get('entry'): raise ValueError('invalid project manifest')
    if not (p/m['entry']).exists(): raise ValueError('missing entry')
    return m
