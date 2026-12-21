"""Command-line entry point for the NOVA reference interpreter."""
import argparse
import json
import sys

from .core import Capability, NovaError, execute_module, load_module


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate and run a NOVA v0.1 JSON graph.")
    parser.add_argument("module", help="Path to a NOVA JSON module")
    parser.add_argument("--graph", help="Graph name (defaults to the first graph)")
    parser.add_argument("--backend", choices=("interpreter", "python"), default="interpreter",
                        help="Execution backend (default: reference interpreter)")
    parser.add_argument("--emit-python", action="store_true",
                        help="Print the Python generated for the selected graph and exit")
    parser.add_argument("--input", action="append", default=[], metavar="NAME=VALUE",
                        help="Supply a graph input (integer, float, [array], true, or false); repeatable")
    parser.add_argument("--receipt", metavar="FILE",
                        help="Run on both backends and write a replayable receipt (hashes of module, inputs, outputs)")
    parser.add_argument("--verify-receipt", metavar="FILE",
                        help="Replay a receipt against MODULE on both backends; exit 0 only if everything matches")
    parser.add_argument("--allow-trace", action="store_true",
                        help="Grant declared Trace.Write capabilities; traced values go to stderr")
    args = parser.parse_args()
    try:
        module = load_module(args.module)
        if args.verify_receipt:
            from .receipt import verify_receipt
            with open(args.verify_receipt, encoding="utf-8") as handle:
                receipt = json.load(handle)
            verify_receipt(receipt, module)
            print(f"receipt verified: {receipt['receipt_sha256']}")
            return 0
        if args.emit_python:
            from .pybackend import compile_graph
            print(compile_graph(module, args.graph).source, end="")
            return 0
        grants = {}
        if args.allow_trace:
            for graph in module.get("graphs", []):
                caps = graph.get("capabilities", {}) if isinstance(graph, dict) else {}
                for cap_name, authority in (caps.items() if isinstance(caps, dict) else []):
                    if authority == "Trace.Write":
                        grants[cap_name] = Capability(
                            "Trace.Write", lambda v, n=cap_name: print(f"trace[{n}]: {v}", file=sys.stderr))
        if args.backend == "python":
            from .pybackend import execute_module_compiled as execute
        else:
            execute = execute_module
        inputs = {}
        for item in args.input:
            name, sep, raw = item.partition("=")
            if not sep or not name:
                raise NovaError(f"Invalid --input {item!r}; expected NAME=VALUE.")
            if raw in ("true", "false"):
                inputs[name] = raw == "true"
            else:
                try:
                    inputs[name] = int(raw)
                except ValueError:
                    try:  # a float (1.5) or an array ([1, 2.5, 3]) for f64 / f64[] inputs
                        inputs[name] = json.loads(raw, parse_constant=lambda c: (_ for _ in ()).throw(ValueError(c)))
                    except (ValueError, RecursionError):
                        raise NovaError(f"Invalid --input value {raw[:40]!r}; use an integer, float, "
                                        "[array], true, or false.") from None
        if args.receipt:
            from .receipt import make_receipt
            receipt = make_receipt(module, args.graph, inputs)
            with open(args.receipt, "w", encoding="utf-8") as handle:
                json.dump(receipt, handle, indent=2, sort_keys=True)
                handle.write("\n")
            result = receipt["outputs"]
        else:
            result = execute(module, args.graph, grants, inputs)
    except (NovaError, OSError, ValueError) as exc:
        print(f"NOVA error: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(result, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
