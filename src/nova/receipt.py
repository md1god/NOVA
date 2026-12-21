"""Verifiable execution receipts (experimental).

A receipt records a module, a graph, its inputs and the result, plus SHA-256 digests over
canonical JSON. ``verify_receipt`` re-executes the embedded module on BOTH backends and
checks that every digest and result reproduces.

What this proves: the claimed result is reproducible from the embedded program and inputs
under NOVA's deterministic semantics. What it does NOT prove: who made the receipt (no
signature), that the program matches a stated hypothesis, or anything about effectful
graphs (receipts are only made for graphs that need no capabilities).
"""
import argparse
import copy
import hashlib
import json
import sys
from typing import Any

from .core import NovaError, execute_module, load_module
from .pybackend import execute_module_compiled

FORMAT = "nova.receipt/0.1"


def canonical(value: Any) -> str:
    """Canonical JSON: sorted keys, no whitespace, no NaN/Infinity, ASCII only."""
    try:
        return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False, ensure_ascii=True)
    except (ValueError, TypeError) as exc:
        raise NovaError(f"Value is not canonically serialisable: {exc}") from None


def digest(value: Any) -> str:
    return hashlib.sha256(canonical(value).encode("ascii")).hexdigest()


def _resolve_graph(module: dict, graph: str | None) -> str:
    names = [g["name"] for g in module["graphs"]]
    if graph is None:
        return names[0]
    if graph not in names:
        raise NovaError(f"Unknown graph {graph!r}.")
    return graph


def make_receipt(source, graph: str | None = None, inputs: dict | None = None) -> dict:
    module = load_module(source)
    graph = _resolve_graph(module, graph)
    inputs = dict(inputs or {})
    result = execute_module(copy.deepcopy(module), graph, {}, inputs)
    return {
        "format": FORMAT,
        "graph": graph,
        "module": module,
        "inputs": inputs,
        "result": result,
        "digests": {"module": digest(module), "inputs": digest(inputs), "result": digest(result)},
        "backends": ["interpreter", "python"],
    }


def verify_receipt(receipt: Any) -> list[str]:
    """Return a list of problems; an empty list means the receipt reproduces."""
    problems: list[str] = []
    try:
        if not isinstance(receipt, dict) or receipt.get("format") != FORMAT:
            return [f"Not a {FORMAT} receipt."]
        for key in ("graph", "module", "inputs", "result", "digests"):
            if key not in receipt:
                return [f"Missing field {key!r}."]
        d = receipt["digests"]
        if not isinstance(d, dict):
            return ["'digests' must be an object."]
        for key in ("module", "inputs", "result"):
            if d.get(key) != digest(receipt[key]):
                problems.append(f"Digest mismatch for {key}.")
        module = load_module(copy.deepcopy(receipt["module"]))
        graph = _resolve_graph(module, receipt["graph"])
        for backend, run in (("interpreter", execute_module), ("python", execute_module_compiled)):
            got = run(copy.deepcopy(module), graph, {}, dict(receipt["inputs"]))
            if digest(got) != digest(receipt["result"]):
                problems.append(f"Result does not reproduce on the {backend} backend.")
    except (NovaError, RecursionError, TypeError, ValueError, KeyError) as exc:
        problems.append(f"Verification error: {str(exc)[:200]}")
    return problems


def _parse_input(item: str):
    name, sep, raw = item.partition("=")
    if not sep or not name:
        raise NovaError(f"Invalid --input {item!r}; expected NAME=VALUE.")
    if raw in ("true", "false"):
        return name, raw == "true"
    try:
        return name, json.loads(raw, parse_constant=lambda c: (_ for _ in ()).throw(ValueError(c)))
    except (ValueError, RecursionError):
        raise NovaError(f"Invalid --input value {raw[:40]!r}.") from None


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="nova-receipt", description="Make or verify NOVA execution receipts.")
    sub = parser.add_subparsers(dest="cmd", required=True)
    mk = sub.add_parser("make", help="Run a module and print a receipt")
    mk.add_argument("module")
    mk.add_argument("--graph")
    mk.add_argument("--input", action="append", default=[], metavar="NAME=VALUE")
    vf = sub.add_parser("verify", help="Re-execute a receipt on both backends")
    vf.add_argument("receipt")
    args = parser.parse_args(argv)
    try:
        if args.cmd == "make":
            receipt = make_receipt(args.module, args.graph, dict(_parse_input(i) for i in args.input))
            print(json.dumps(receipt, indent=2, sort_keys=True))
            return 0
        with open(args.receipt, encoding="utf-8") as handle:
            receipt = json.load(handle)
        problems = verify_receipt(receipt)
    except (NovaError, OSError, ValueError, RecursionError) as exc:
        print(f"NOVA error: {exc}", file=sys.stderr)
        return 2
    if problems:
        for p in problems:
            print(f"FAIL: {p}", file=sys.stderr)
        return 1
    print("VERIFIED: receipt reproduces on both backends.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
