#!/usr/bin/env python3
from __future__ import annotations
import argparse, json, os, shutil, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
from nova.text import parse_text
from nova.core import execute_module

EXPECTED = {'lit': 7, 'add': 5, 'sub': 6, 'mul': 42, 'eq_true': True, 'eq_false': False}


def run_stage1_rust() -> dict:
    cargo = shutil.which('cargo') or (str(Path.home()/'.cargo/bin/cargo') if (Path.home()/'.cargo/bin/cargo').exists() else None)
    if cargo is None:
        return {'stage': 'stage1-rust', 'ok': False, 'error': 'cargo not available'}
    manifest = ROOT / 'bootstrap/rust/Cargo.toml'
    p = subprocess.run([cargo, 'test', '--quiet', '--manifest-path', str(manifest)], cwd=ROOT, capture_output=True, text=True)
    return {'stage': 'stage1-rust', 'ok': p.returncode == 0, 'returncode': p.returncode, 'stdout_tail': p.stdout.splitlines()[-10:], 'stderr_tail': p.stderr.splitlines()[-10:]}


def run_stage2_nova() -> dict:
    src = (ROOT / 'bootstrap/nova/core_subset.nova').read_text(encoding='utf-8')
    module = parse_text(src)
    result = execute_module(module)
    ok = all(result.get(k) == v for k, v in EXPECTED.items())
    return {'stage': 'stage2-nova', 'ok': ok, 'result': result, 'expected': EXPECTED}


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--json', action='store_true')
    args = ap.parse_args(argv)
    report = {'format': 'nova-bootstrap-report/0.1', 'stages': [run_stage1_rust(), run_stage2_nova()]}
    report['ok'] = all(s.get('ok') for s in report['stages'])
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        for s in report['stages']:
            status = 'OK' if s.get('ok') else 'FAIL'
            name = s['stage']
            print(f'[{status}] {name}')
        print('ALL OK' if report['ok'] else 'FAILED')
    return 0 if report['ok'] else 1

if __name__ == '__main__':
    raise SystemExit(main())
