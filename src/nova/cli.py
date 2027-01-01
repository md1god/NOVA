"""Command-line entry point for the NOVA reference interpreter."""
import argparse
import json
from pathlib import Path
import sys

from .core import Budget, Capability, NovaError, execute_module, load_module, release_capabilities
from .errors import ErrorCategory, ErrorCode, hint_for_code
from .json_limits import preflight_json_tokens


def main() -> int:
    if len(sys.argv) > 1 and sys.argv[1] == "test":
        from .text import collect_tests, parse_text
        from .core import validate_module
        from pathlib import Path as _Path
        if len(sys.argv) < 3:
            print("usage: nova test FILE.nova", file=sys.stderr)
            return 2
        path = sys.argv[2]
        try:
            src = _Path(path).read_text(encoding="utf-8")
            module = parse_text(src)  # Includes UTF-8, size, line-count, and test-block preflight.
            tests = collect_tests(src)
            if not tests:
                print(f"no tests found in {path}")
                return 0
            validate_module(module)
        except (NovaError, OSError, UnicodeError) as exc:
            print(f"NOVA error: {exc}", file=sys.stderr)
            return 2
        failed = 0
        for t in tests:
            graph = t.get("graph") or "main"
            try:
                out = execute_module(module, graph, {}, t.get("inputs", {}))
            except Exception as e:
                print(f"FAIL {t['name']}: runtime error: {e}")
                failed += 1
                continue
            exp = t.get("expect", {})
            ok = True
            for k, v in exp.items():
                if out.get(k) != v:
                    print(f"FAIL {t['name']}: {k} expected {v!r} got {out.get(k)!r}")
                    ok = False
            if ok:
                print(f"ok   {t['name']}")
            else:
                failed += 1
        print(f"{len(tests)-failed}/{len(tests)} passed")
        return 1 if failed else 0
    parser = argparse.ArgumentParser(description="Validate and run a NOVA v0.1 JSON graph.")
    parser.add_argument("module", help="Path to a NOVA JSON module")
    parser.add_argument("--graph", help="Graph name (defaults to `main` if the module has one, else the first graph)")
    parser.add_argument("--backend", choices=("interpreter", "python"), default="interpreter",
                        help="Execution backend (default: reference interpreter)")
    parser.add_argument("--emit-python", action="store_true",
                        help="Print the Python generated for the selected graph and exit")
    parser.add_argument("--input", action="append", default=[], metavar="NAME=VALUE",
                        help="Supply a graph input (integer, float, [array], true, or false); repeatable")
    parser.add_argument("--trace-nodes", action="store_true",
                        help="Print each executed node's value to stderr (interpreter backend only)")
    parser.add_argument("--allow-trace", action="store_true",
                        help="Grant declared Trace.Write capabilities; traced values go to stderr")
    parser.add_argument("--allow-file-read", action="append", default=[], metavar="NAME=ROOT",
                        help="Grant a File.Read capability scoped to an absolute ROOT directory; repeatable")
    parser.add_argument("--max-steps", type=int, metavar="N",
                        help="Abort if more than N nodes execute (interpreter backend only)")
    parser.add_argument("--max-work", type=int, metavar="N",
                        help="Abort if estimated work units exceed N (interpreter backend only)")
    parser.add_argument("--max-cells", type=int, metavar="N",
                        help="Abort if node results hold more than N cells (scalars and array elements; "
                             "interpreter backend only)")
    parser.add_argument("--json", action="store_true",
                        help="Emit machine-readable JSON errors to stderr (uses stable C6 error codes)")
    args = parser.parse_args()
    grants: dict = {}
    try:
        # Inline JSON must bypass filesystem probing: a large JSON argument may
        # exceed the platform's filename limit even though it is valid module text.
        inline_json = args.module.lstrip().startswith("{") or "\n" in args.module
        if not inline_json:
            module_arg = Path(args.module)
            try:
                is_directory = module_arg.is_dir()
                exists = module_arg.exists() if not is_directory else True
            except (OSError, ValueError) as exc:
                raise NovaError(f"Invalid module path {args.module!r}: {exc}") from None
            if is_directory:
                raise NovaError(f"Module path {args.module!r} is a directory, not a file.")
            if not exists:
                raise NovaError(f"Module file not found: {args.module}")
        module = load_module(args.module)
        if args.emit_python:
            from .pybackend import compile_graph
            print(compile_graph(module, args.graph).source, end="")
            return 0
        if args.allow_trace:
            for graph in module.get("graphs", []):
                caps = graph.get("capabilities", {}) if isinstance(graph, dict) else {}
                for cap_name, authority in (caps.items() if isinstance(caps, dict) else []):
                    if authority == "Trace.Write":
                        grants[cap_name] = Capability(
                            "Trace.Write", lambda v, n=cap_name: print(f"trace[{n}]: {v}", file=sys.stderr))
        for item in args.allow_file_read:
            name, sep, root = item.partition("=")
            if not sep or not name or not root:
                raise NovaError(f"Invalid --allow-file-read {item!r}; expected NAME=ROOT.")
            if name in grants:
                raise NovaError(f"Duplicate capability grant {name!r}.")
            grants[name] = Capability("File.Read", scope=root)
        inputs = {}
        for item in args.input:
            name, sep, raw = item.partition("=")
            if not sep or not name:
                raise NovaError(f"Invalid --input {item!r}; expected NAME=VALUE.")
            if name in inputs:
                raise NovaError(f"Duplicate --input {name!r}.")
            if raw in ("true", "false"):
                inputs[name] = raw == "true"
            else:
                try:
                    inputs[name] = int(raw)
                except ValueError:
                    try:  # a float (1.5) or an array ([1, 2.5, 3]) for f64 / f64[] inputs
                        preflight_json_tokens(raw, f"--input {name}")
                        inputs[name] = json.loads(raw, parse_constant=lambda c: (_ for _ in ()).throw(ValueError(c)))
                    except (ValueError, RecursionError):
                        raise NovaError(f"Invalid --input value {raw[:40]!r}; use an integer, float, "
                                        "[array], true, or false.") from None
        budget = None
        if args.max_steps is not None or args.max_work is not None or args.max_cells is not None:
            if args.backend != "interpreter":
                raise NovaError("--max-steps/--max-work/--max-cells are only available with the interpreter backend.")
            for flag, v in (("--max-steps", args.max_steps), ("--max-work", args.max_work), ("--max-cells", args.max_cells)):
                if v is not None and v < 1:
                    raise NovaError(f"{flag} must be at least 1.")
            budget = Budget(args.max_steps, args.max_work, args.max_cells)
        if args.trace_nodes:
            if args.backend != "interpreter":
                raise NovaError("--trace-nodes is only available with the interpreter backend.")
            node_trace: list = []
            result = execute_module(module, args.graph, grants, inputs, node_trace=node_trace, budget=budget)
            for node_id, op, value in node_trace:
                print(f"node {node_id} [{op}] = {str(value)[:200]}", file=sys.stderr)
        elif args.backend == "python":
            from .pybackend import execute_module_compiled
            result = execute_module_compiled(module, args.graph, grants, inputs)
        else:
            result = execute_module(module, args.graph, grants, inputs, budget=budget)
    except (NovaError, OSError) as exc:
        if isinstance(exc, NovaError):
            err = exc
        else:
            err = NovaError(
                str(exc),
                code=ErrorCode.VALIDATION_ERROR,
                category=ErrorCategory.VALIDATION,
                payload={"exception": type(exc).__name__},
            )
        if args.json:
            payload = err.to_dict()
            payload["hint"] = hint_for_code(err.code)
            print(json.dumps(payload, indent=2, sort_keys=True), file=sys.stderr)
        else:
            print(f"NOVA error: {err}", file=sys.stderr)
        return 2
    finally:  # success and error paths both release what the run was granted
        release_capabilities(grants)
    print(json.dumps(result, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
