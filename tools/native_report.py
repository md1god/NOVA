#!/usr/bin/env python3
from __future__ import annotations
import argparse, json, os, subprocess, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUT = ROOT / 'benchmarks/NATIVE-RESULTS.md'

def main(argv=None):
    parser = argparse.ArgumentParser(description='Generate the native comparison report.')
    parser.add_argument('--out', default=None, help='Output path (default: benchmarks/NATIVE-RESULTS.md)')
    args = parser.parse_args(argv)
    p=subprocess.run([sys.executable, str(ROOT/'tools/compare_native.py'), '--json'], cwd=ROOT, capture_output=True, text=True)
    if p.returncode != 0:
        sys.stderr.write(p.stdout+p.stderr); return 1
    r=json.loads(p.stdout)
    lines=['# Native comparison report (slice)','','- format: ' + r['format'], '- all_output_ok: ' + str(r['all_output_ok']).lower(), '- workloads: ' + ', '.join(w['workload'] for w in r.get('workloads',[])), '']
    for w in r.get('workloads', []):
        lines += [f"## Workload: {w['workload']}", f"- expected: ", f"- all_output_ok: {str(w['all_output_ok']).lower()}", '', '| name | output_ok | run_seconds | artifact_bytes | notes |', '|---|---:|---:|---:|---|']
        for x in w['results']:
            run=x.get('run') or {}
            comp=x.get('compile') or {}
            size=''; note=''
            exe=(run.get('cmd') or [None])[0]
            if x['name'] == 'python':
                size = os.path.getsize(exe) if exe and os.path.exists(exe) else ''
                note='python interpreter size (not program binary)'
            elif exe and os.path.exists(exe):
                try: size=os.path.getsize(exe)
                except Exception: pass
                note='compiled executable'
            elif comp.get('source_bytes'):
                size=comp.get('source_bytes'); note='source bytes'
            lines.append('| ' + x['name'] + ' | ' + str(x['output_ok']).lower() + ' | ' + str(run.get('seconds','')) + ' | ' + str(size) + ' | ' + note + ' |')
        lines.append('')
    out='\n'.join(lines)+'\n'
    target = Path(args.out) if args.out else DEFAULT_OUT
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(out, encoding='utf-8')
    print(out)
    return 0
if __name__=='__main__': raise SystemExit(main())
