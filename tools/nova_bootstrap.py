#!/usr/bin/env python3
from __future__ import annotations
import argparse, json, shutil, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
from nova.text import parse_text
from nova.core import execute_module

EXPECTED = {'lit': 7, 'add': 5, 'sub': 6, 'mul': 42, 'eq_true': True, 'eq_false': False}
FORMAT = 'nova-bootstrap-report/0.1'


def run_stage1_rust() -> dict:
    cargo = shutil.which('cargo') or (str(Path.home()/'.cargo/bin/cargo') if (Path.home()/'.cargo/bin/cargo').exists() else None)
    if cargo is None:
        return {'stage': 'stage1-rust', 'ok': False, 'error': 'cargo not available'}
    manifest = ROOT / 'bootstrap/rust/Cargo.toml'
    p = subprocess.run([cargo, 'test', '--quiet', '--manifest-path', str(manifest)], cwd=ROOT, capture_output=True, text=True)
    return {
        'stage': 'stage1-rust', 'ok': p.returncode == 0, 'returncode': p.returncode,
        'stdout_tail': p.stdout.splitlines()[-10:], 'stderr_tail': p.stderr.splitlines()[-10:],
    }


def run_stage2_nova() -> dict:
    src = (ROOT / 'bootstrap/nova/core_subset.nova').read_text(encoding='utf-8')
    module = parse_text(src)
    result = execute_module(module)
    ok = all(result.get(k) == v for k, v in EXPECTED.items())
    return {'stage': 'stage2-nova', 'ok': ok, 'result': result, 'expected': EXPECTED}


def run_stage3_rust_compiler() -> dict:
    cargo = shutil.which('cargo') or (str(Path.home()/'.cargo/bin/cargo') if (Path.home()/'.cargo/bin/cargo').exists() else None)
    if cargo is None:
        return {'stage': 'stage3-rust-compiler', 'ok': False, 'error': 'cargo not available'}
    manifest = ROOT / 'bootstrap/compiler_rs/Cargo.toml'
    src = (ROOT / 'bootstrap/nova/core_subset.nova').read_text(encoding='utf-8')
    p = subprocess.run([cargo, 'run', '--quiet', '--manifest-path', str(manifest)], cwd=ROOT, input=src, capture_output=True, text=True)
    if p.returncode != 0:
        return {'stage': 'stage3-rust-compiler', 'ok': False, 'returncode': p.returncode, 'stderr_tail': p.stderr.splitlines()[-10:]}
    module = json.loads(p.stdout)
    result = execute_module(module)
    ok = all(result.get(k) == v for k, v in EXPECTED.items())
    return {'stage': 'stage3-rust-compiler', 'ok': ok, 'result': result, 'expected': EXPECTED}


def make_report() -> dict:
    report = {'format': FORMAT, 'stages': [run_stage1_rust(), run_stage2_nova(), run_stage3_rust_compiler()]}
    report['ok'] = all(s.get('ok') for s in report['stages'])
    return report


def normalize_report(report: dict) -> dict:
    # Remove volatile tails for reproducibility comparison.
    out = json.loads(json.dumps(report))
    for s in out.get('stages', []):
        s.pop('stdout_tail', None)
        s.pop('stderr_tail', None)
    return out


def cmd_run(args) -> int:
    report = make_report()
    if args.out:
        Path(args.out).write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        for s in report['stages']:
            status = 'OK' if s.get('ok') else 'FAIL'
            name = s['stage']
            print('[' + status + '] ' + name)
        print('ALL OK' if report['ok'] else 'FAILED')
    return 0 if report['ok'] else 1


def cmd_rebuild(args) -> int:
    # U15-4/5 slice: run twice and compare normalized reports.
    r1 = make_report()
    r2 = make_report()
    n1, n2 = normalize_report(r1), normalize_report(r2)
    same = n1 == n2
    result = {'format': 'nova-bootstrap-rebuild/0.1', 'ok': bool(r1.get('ok') and r2.get('ok') and same), 'same_normalized_report': same, 'run1_ok': r1.get('ok'), 'run2_ok': r2.get('ok'), 'normalized_report': n1}
    if args.out:
        Path(args.out).write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print('REBUILD OK' if result['ok'] else 'REBUILD FAILED')
        print('same_normalized_report=' + str(same))
    return 0 if result['ok'] else 1


def main(argv=None):
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest='cmd')
    runp = sub.add_parser('run', help='Run bootstrap stages and emit report')
    runp.add_argument('--json', action='store_true')
    runp.add_argument('--out')
    reb = sub.add_parser('rebuild', help='Run twice and compare normalized reports (U15-4/5 slice)')
    reb.add_argument('--json', action='store_true')
    reb.add_argument('--out')
    # backward compat: no subcommand
    ap.add_argument('--json', action='store_true')
    ap.add_argument('--out')
    args = ap.parse_args(argv)
    if args.cmd == 'rebuild':
        return cmd_rebuild(args)
    # default run
    if args.cmd is None:
        # mimic old behavior
        class A: pass
        a=A(); a.json=args.json; a.out=args.out
        return cmd_run(a)
    return cmd_run(args)

if __name__ == '__main__':
    raise SystemExit(main())
