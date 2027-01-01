#!/usr/bin/env python3
from __future__ import annotations
import argparse, json, shutil, statistics, subprocess, sys, time
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'src'))
from nova.core import load_module
from nova.native import build_executable

WORKLOADS = [
    {"name":"add", "nova":"examples/add.json", "graph":"main", "expected":'{"answer":42}', "c":"benchmarks/native-comparisons/add.c", "cpp":"benchmarks/native-comparisons/add.cpp", "rs":"benchmarks/native-comparisons/add.rs", "py":"benchmarks/native-comparisons/add.py"},
    {"name":"arith", "nova":"benchmarks/native-comparisons/arith.json", "graph":"main", "expected":'{"result":39}', "c":"benchmarks/native-comparisons/arith.c", "cpp":"benchmarks/native-comparisons/arith.cpp", "rs":"benchmarks/native-comparisons/arith.rs", "py":"benchmarks/native-comparisons/arith.py"},
    {"name":"mul", "nova":"benchmarks/native-comparisons/mul.json", "graph":"main", "expected":'{"result":42}', "c":"benchmarks/native-comparisons/mul.c", "cpp":"benchmarks/native-comparisons/mul.cpp", "rs":"benchmarks/native-comparisons/mul.rs", "py":"benchmarks/native-comparisons/mul.py"},
]


def run_cmd(cmd, cwd=None, runs=1):
    samples = []
    last = None
    for _ in range(max(1, runs)):
        t0 = time.perf_counter()
        p = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True)
        dt = time.perf_counter() - t0
        last = {'cmd': cmd, 'returncode': p.returncode, 'stdout': p.stdout.strip(), 'stderr': p.stderr.strip(), 'seconds': round(dt, 6)}
        samples.append(dt)
    if last is None:
        last = {'cmd': cmd, 'returncode': None, 'stdout': '', 'stderr': 'not run', 'seconds': 0.0}
    stats = {
        'runs': len(samples),
        'seconds_min': round(min(samples), 6) if samples else 0.0,
        'seconds_median': round(statistics.median(samples), 6) if samples else 0.0,
        'seconds_mean': round(statistics.fmean(samples), 6) if samples else 0.0,
    }
    last['timing'] = stats
    return last


def _compile_and_run(name, compiler, compile_cmd, exe, run_cmd_args, runs):
    c = run_cmd(compile_cmd)
    r = run_cmd(run_cmd_args, runs=runs) if c['returncode'] == 0 else {'returncode': None, 'stdout': '', 'stderr': 'compile failed', 'seconds': 0.0, 'timing': {'runs': 0, 'seconds_min': 0.0, 'seconds_median': 0.0, 'seconds_mean': 0.0}}
    return {'name': name, 'compiler': compiler, 'compile': c, 'run': r}


def run_workload(w, tmp, runs=1):
    results = []
    expected = w['expected']
    cc = shutil.which('cc') or shutil.which('gcc')
    if cc:
        exe = tmp / (w['name'] + '_c')
        results.append(_compile_and_run('c', cc, [cc, '-O2', '-o', str(exe), str(ROOT / w['c'])], exe, [str(exe)], runs))
    cxx = shutil.which('c++') or shutil.which('g++') or shutil.which('clang++')
    if cxx:
        exe = tmp / (w['name'] + '_cpp')
        results.append(_compile_and_run('cpp', cxx, [cxx, '-O2', '-std=c++17', '-o', str(exe), str(ROOT / w['cpp'])], exe, [str(exe)], runs))
    rustc = shutil.which('rustc') or (str(Path.home() / '.cargo/bin/rustc') if (Path.home() / '.cargo/bin/rustc').exists() else None)
    if rustc:
        exe = tmp / (w['name'] + '_rs')
        results.append(_compile_and_run('rust', rustc, [rustc, '-O', str(ROOT / w['rs']), '-o', str(exe)], exe, [str(exe)], runs))
    r = run_cmd([sys.executable, str(ROOT / w['py'])], runs=runs)
    results.append({'name': 'python', 'compiler': sys.executable, 'compile': None, 'run': r})
    mod = load_module(ROOT / w['nova'])
    exe = tmp / (w['name'] + '_nova')
    try:
        b = build_executable(mod, exe, graph_name=w['graph'], force=True)
        r = run_cmd([str(exe)], runs=runs)
        results.append({'name': 'nova-native', 'compiler': b.compiler, 'compile': {'returncode': 0, 'compiler': b.compiler, 'source_bytes': b.source_bytes}, 'run': r})
    except Exception as e:
        results.append({'name': 'nova-native', 'compiler': None, 'compile': {'returncode': 1, 'error': str(e)}, 'run': {'returncode': None, 'stdout': '', 'stderr': str(e), 'seconds': 0.0, 'timing': {'runs': 0, 'seconds_min': 0.0, 'seconds_median': 0.0, 'seconds_mean': 0.0}}})
    for item in results:
        item['output_ok'] = item['run'].get('stdout') == expected
    return {'workload': w['name'], 'expected': expected, 'all_output_ok': all(x['output_ok'] for x in results), 'results': results}


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--json', action='store_true')
    ap.add_argument('--runs', type=int, default=3, help='timed runs per command (default: 3)')
    args = ap.parse_args(argv)
    runs = max(1, args.runs)
    tmp = Path('/tmp/nova-compare')
    tmp.mkdir(exist_ok=True)
    workloads = [run_workload(w, tmp, runs=runs) for w in WORKLOADS]
    report = {'format': 'nova-native-compare/0.3', 'runs': runs, 'all_output_ok': all(w['all_output_ok'] for w in workloads), 'workloads': workloads}
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report['all_output_ok'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
