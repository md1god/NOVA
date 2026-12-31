#!/usr/bin/env python3
from __future__ import annotations
import argparse, json, shutil, subprocess, sys, time
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'src'))
from nova.core import load_module
from nova.native import build_executable

def run_cmd(cmd, cwd=None):
    t0=time.perf_counter(); p=subprocess.run(cmd,cwd=cwd,capture_output=True,text=True); dt=time.perf_counter()-t0
    return {'cmd':cmd,'returncode':p.returncode,'stdout':p.stdout.strip(),'stderr':p.stderr.strip(),'seconds':round(dt,6)}

def main(argv=None):
    ap=argparse.ArgumentParser()
    ap.add_argument('--json',action='store_true')
    args=ap.parse_args(argv)
    bench=ROOT/'benchmarks/native-comparisons'
    tmp=Path('/tmp/nova-compare'); tmp.mkdir(exist_ok=True)
    results=[]
    # C
    cc=shutil.which('cc') or shutil.which('gcc')
    if cc:
        exe=tmp/'add_c'; c=run_cmd([cc,'-O2','-o',str(exe),str(bench/'add.c')])
        r=run_cmd([str(exe)]) if c['returncode']==0 else {'returncode':None,'stdout':'','stderr':'compile failed','seconds':0}
        results.append({'name':'c','compile':c,'run':r})
    # Rust
    rustc=shutil.which('rustc') or (str(Path.home()/'.cargo/bin/rustc') if (Path.home()/'.cargo/bin/rustc').exists() else None)
    if rustc:
        exe=tmp/'add_rs'; c=run_cmd([rustc,'-O',str(bench/'add.rs'),'-o',str(exe)])
        r=run_cmd([str(exe)]) if c['returncode']==0 else {'returncode':None,'stdout':'','stderr':'compile failed','seconds':0}
        results.append({'name':'rust','compile':c,'run':r})
    # Python
    py=sys.executable
    r=run_cmd([py,str(bench/'add.py')])
    results.append({'name':'python','compile':None,'run':r})
    # NOVA native
    mod=load_module(ROOT/'examples/add.json')
    exe=tmp/'add_nova'
    try:
        b=build_executable(mod, exe, graph_name='main', force=True)
        r=run_cmd([str(exe)])
        results.append({'name':'nova-native','compile':{'returncode':0,'compiler':b.compiler,'source_bytes':b.source_bytes},'run':r})
    except Exception as e:
        results.append({'name':'nova-native','compile':{'returncode':1,'error':str(e)},'run':{'returncode':None,'stdout':'','stderr':str(e),'seconds':0}})
    # normalize outputs
    for item in results:
        item['output_ok']=item['run'].get('stdout')=='{\"answer\":42}'
    report={'format':'nova-native-compare/0.1','all_output_ok':all(x['output_ok'] for x in results),'results':results}
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report['all_output_ok'] else 1
if __name__=='__main__': raise SystemExit(main())
