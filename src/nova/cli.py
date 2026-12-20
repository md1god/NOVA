"""Command-line entry point for the NOVA reference interpreter."""
import argparse
import json
import sys

from .core import NovaError, execute_module, load_module


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate and run a NOVA v0.1 JSON graph.")
    parser.add_argument("module", help="Path to a NOVA JSON module")
    parser.add_argument("--graph", help="Graph name (defaults to the first graph)")
    args = parser.parse_args()
    try:
        module = load_module(args.module)
        result = execute_module(module, args.graph)
    except (NovaError, OSError) as exc:
        print(f"NOVA error: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(result, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
