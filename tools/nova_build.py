#!/usr/bin/env python3
from __future__ import annotations
import argparse, json, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
from nova.core import load_module
from nova.native import build_executable, build_source_map, compile_object, write_source_map


def main(argv=None):
    ap = argparse.ArgumentParser(description='Build a NOVA module into a host-native executable (supported scalar subset).')
    ap.add_argument('module', help='Path to .nova/.json module')
    ap.add_argument('-o','--output', required=True, help='Output executable or object path')
    ap.add_argument('--graph', help='Graph/function name (default: module entry)')
    ap.add_argument('--force', action='store_true')
    ap.add_argument('--compiler', help='C compiler path/name (default: cc/gcc/clang)')
    ap.add_argument('--debug', action='store_true', help='Emit debug symbols (-g)')
    ap.add_argument('--emit-object', action='store_true', help='Compile to a relocatable object instead of linking')
    ap.add_argument('--link-flag', action='append', default=[], help='Allow-listed linker flag; repeatable')
    ap.add_argument('--source-map', help='Write generated-C to graph-node source map JSON here')
    args = ap.parse_args(argv)

    module = load_module(Path(args.module))
    if args.emit_object:
        obj = compile_object(
            module, args.output, graph_name=args.graph, compiler=args.compiler,
            force=args.force, debug=args.debug,
        )
        if args.source_map:
            write_source_map(args.source_map, obj.source_map)
        print(json.dumps({
            'ok': True, 'kind': 'object', 'output': str(obj.path), 'graph': obj.graph,
            'compiler': obj.compiler, 'source_bytes': obj.source_bytes,
            'debug': obj.debug, 'source_map': args.source_map,
        }, ensure_ascii=False))
        return 0
    build = build_executable(
        module, args.output, graph_name=args.graph, compiler=args.compiler,
        force=args.force, debug=args.debug, link_flags=tuple(args.link_flag),
    )
    if args.source_map:
        write_source_map(args.source_map, build_source_map(module, build.graph))
    print(json.dumps({
        'ok': True, 'kind': 'executable', 'output': str(build.executable), 'graph': build.graph,
        'compiler': build.compiler, 'source_bytes': build.source_bytes, 'debug': build.debug,
        'link_flags': list(build.link_flags), 'source_map': args.source_map,
    }, ensure_ascii=False))
    return 0

if __name__ == '__main__':
    try:
        raise SystemExit(main())
    except Exception as e:
        print(str(e), file=sys.stderr)
        raise SystemExit(1)
