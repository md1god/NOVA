#!/usr/bin/env python3
"""U4-1 backend prototype probe.

Probes LLVM/Clang, MLIR, and Cranelift tool availability and records a
deterministic report for a representative workload. Does not fake compilation.
"""
from __future__ import annotations

import json
import shutil
import subprocess
import tempfile
from pathlib import Path

REPRESENTATIVE_C = r'''
#include <stdint.h>
int32_t nova_add(int32_t a, int32_t b) { return a + b; }
'''

TOOLS = {
    'clang': ['clang', '--version'],
    'llc': ['llc', '--version'],
    'mlir-opt': ['mlir-opt', '--version'],
    'mlir-translate': ['mlir-translate', '--version'],
    'rustc': ['rustc', '--version'],
    'wasmtime': ['wasmtime', '--version'],
}


def _run(cmd, cwd=None, timeout=30):
    try:
        p = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, timeout=timeout)
        return {'ok': p.returncode == 0, 'returncode': p.returncode, 'stdout': (p.stdout or '')[:500], 'stderr': (p.stderr or '')[:500]}
    except Exception as e:
        return {'ok': False, 'error': str(e)[:300]}


def probe() -> dict:
    tools = {}
    for name, cmd in TOOLS.items():
        path = shutil.which(cmd[0])
        tools[name] = {'found': bool(path), 'path': path}
        if path:
            tools[name]['version_probe'] = _run(cmd)
    results = {'format': 'nova.backend-probe/0.1', 'tools': tools, 'prototypes': {}}

    # LLVM/Clang prototype: compile representative C to object if clang exists.
    if tools['clang']['found']:
        with tempfile.TemporaryDirectory() as td:
            src = Path(td) / 'rep.c'
            obj = Path(td) / 'rep.o'
            src.write_text(REPRESENTATIVE_C)
            results['prototypes']['llvm_clang'] = _run(['clang', '-c', '-O2', str(src), '-o', str(obj)], cwd=td)
            results['prototypes']['llvm_clang']['artifact_exists'] = obj.exists()
    else:
        results['prototypes']['llvm_clang'] = {'ok': False, 'skipped': 'clang not found'}

    # MLIR path: only probe availability (no NOVA->MLIR lowering exists).
    if tools.get('mlir-opt', {}).get('found'):
        results['prototypes']['mlir'] = {'ok': False, 'skipped': 'mlir-opt found but NOVA->MLIR lowering not implemented'}
    else:
        results['prototypes']['mlir'] = {'ok': False, 'skipped': 'mlir-opt not found; NOVA->MLIR lowering not implemented'}

    # Cranelift: no direct tool probe here; report not implemented.
    results['prototypes']['cranelift'] = {'ok': False, 'skipped': 'Cranelift prototype path not implemented in this harness'}

    return results


def main():
    r = probe()
    print(json.dumps(r, ensure_ascii=False, indent=2, sort_keys=True))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
