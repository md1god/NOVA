#!/usr/bin/env python3
from __future__ import annotations
import argparse, json, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
from nova.core import load_module
from nova.native import build_executable


def main(argv=None):
    ap = argparse.ArgumentParser(description='Build a NOVA module into a host-native executable (supported scalar subset).')
    ap.add_argument('module', help='Path to .nova/.json module')
    ap.add_argument('-o','--output', required=True, help='Output executable path')
    ap.add_argument('--graph', help='Graph/function name (default: module entry)')
    ap.add_argument('--force', action='store_true')
    ap.add_argument('--compiler', help='C compiler path/name (default: cc/gcc/clang)')
    args = ap.parse_args(argv)

    module = load_module(Path(args.module))
    build = build_executable(module, args.output, graph_name=args.graph, compiler=args.compiler, force=args.force)
    print(json.dumps({'ok': True, 'output': str(build.executable), 'graph': build.graph, 'compiler': build.compiler, 'source_bytes': build.source_bytes}, ensure_ascii=False))
    return 0

if __name__ == '__main__':
    try:
        raise SystemExit(main())
    except Exception as e:
        print(str(e), file=sys.stderr)
        raise SystemExit(1)
