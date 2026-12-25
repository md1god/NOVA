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

from .core import NovaError, _unique_json_object, default_graph_name, execute_module, load_module, validate_module
from .pybackend import execute_module_compiled

FORMAT = "nova.receipt/0.1"
FORMAT_V2 = "nova.receipt/0.2"
ENSURE_PREFIX = "ensure:"


def canonical(value: Any) -> str:
    """Canonical JSON: sorted keys, no whitespace, no NaN/Infinity, ASCII only."""
    try:
        return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False, ensure_ascii=True)
    except (ValueError, TypeError) as exc:
        raise NovaError(f"Value is not canonically serialisable: {exc}") from None


def digest(value: Any) -> str:
    return hashlib.sha256(canonical(value).encode("ascii")).hexdigest()


def _resolve_graph(module: dict, graph: str | None) -> str:
    if not isinstance(module, dict):
        raise NovaError("A NOVA module must be an object.")
    graphs = module.get("graphs")
    if not isinstance(graphs, list) or not graphs:
        raise NovaError("Module must contain a non-empty graphs array.")
    names = []
    for item in graphs:
        if not isinstance(item, dict):
            raise NovaError("Each graph must be an object.")
        name = item.get("name")
        if not isinstance(name, str) or not name.strip():
            raise NovaError("Each graph needs a non-empty name.")
        names.append(name)
    if graph is None:
        return default_graph_name(names)
    if graph not in names:
        raise NovaError(f"Unknown graph {graph!r}.")
    return graph


def _verdict_run(module: dict, graph: str, inputs: dict, run) -> tuple[dict, dict]:
    """Run ``graph`` with its ``ensures`` turned into recorded verdicts instead of aborting.

    ``requires`` still abort (a violated precondition means the inputs are outside the program's domain,
    so there is no result to certify). Each ensured node becomes an extra output ``ensure:<id>``;
    nothing in the runtimes changes, so every backend computes verdicts the same way.
    Returns (result, verdicts).
    """
    view = copy.deepcopy(module)
    g = next(x for x in view["graphs"] if x["name"] == graph)
    ensures = list(g.pop("ensures", []))
    outputs = g.setdefault("outputs", {})
    for node_id in ensures:
        name = ENSURE_PREFIX + node_id
        if name in outputs:
            raise NovaError(f"Output name {name!r} is reserved for contract verdicts.")
        outputs[name] = f"{node_id}.value"
    got = run(view, graph, {}, dict(inputs))
    verdicts = {node_id: got.pop(ENSURE_PREFIX + node_id) for node_id in ensures}
    return got, verdicts


def _contracts_block(ensures: list, verdicts: dict) -> dict:
    holds = all(verdicts[i] is True for i in ensures)
    return {"ensures": ensures, "verdicts": verdicts, "outcome": "holds" if holds else "violated"}


def contract_outcome(receipt: dict) -> str:
    """'none' (no contracts were checked: unchecked), 'holds' or 'violated'. Meaningful only after verify."""
    if isinstance(receipt, dict) and receipt.get("format") == FORMAT_V2:
        return str(receipt["contracts"]["outcome"])
    return "none"


def make_receipt(source, graph: str | None = None, inputs: dict | None = None) -> dict:
    module = load_module(source)
    orders = validate_module(module)
    graph = _resolve_graph(module, graph)
    inputs = dict(inputs or {})
    ensures = next(g for g in module["graphs"] if g["name"] == graph).get("ensures", [])
    if ensures:
        def run_validated(view, selected, grants, supplied):
            return execute_module(view, selected, grants, supplied, _orders=orders)

        result, verdicts = _verdict_run(module, graph, inputs, run_validated)
        block = _contracts_block(list(ensures), verdicts)
        return {
            "format": FORMAT_V2, "graph": graph, "module": module, "inputs": inputs,
            "result": result, "contracts": block,
            "digests": {"module": digest(module), "inputs": digest(inputs), "result": digest(result),
                        "contracts": digest(block)},
            "backends": ["interpreter", "python"],
        }
    result = execute_module(copy.deepcopy(module), graph, {}, inputs, _orders=orders)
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
        v2 = isinstance(receipt, dict) and receipt.get("format") == FORMAT_V2
        if not isinstance(receipt, dict) or receipt.get("format") not in (FORMAT, FORMAT_V2):
            return [f"Not a {FORMAT} or {FORMAT_V2} receipt."]
        allowed = {"format", "graph", "module", "inputs", "result", "digests", "backends", "contracts"}
        unknown = sorted(k for k in receipt if k not in allowed)
        if unknown:
            return [f"Unknown receipt field {k!r}." for k in unknown]
        for key in ("graph", "module", "inputs", "result", "digests", "backends") + (("contracts",) if v2 else ()):
            if key not in receipt:
                return [f"Missing field {key!r}."]
        if receipt["backends"] != ["interpreter", "python"]:
            return ["'backends' must be exactly ['interpreter', 'python']."]
        if not isinstance(receipt["graph"], str) or not receipt["graph"].strip():
            return ["'graph' must be a non-empty string."]
        if not isinstance(receipt["module"], dict):
            return ["'module' must be an object."]
        if not isinstance(receipt["inputs"], dict):
            return ["'inputs' must be an object."]
        if not isinstance(receipt["result"], dict):
            return ["'result' must be an object."]
        if not v2 and "contracts" in receipt:
            return ["A 0.1 receipt cannot carry contract verdicts."]
        if v2 and not isinstance(receipt["contracts"], dict):
            return ["'contracts' must be an object."]
        d = receipt["digests"]
        if not isinstance(d, dict):
            return ["'digests' must be an object."]
        expected_digest_keys = {"module", "inputs", "result"} | ({"contracts"} if v2 else set())
        missing_digests = expected_digest_keys - d.keys()
        unknown_digests = d.keys() - expected_digest_keys
        if missing_digests or unknown_digests:
            schema_problems = [f"Missing digest field {key!r}." for key in sorted(missing_digests)]
            schema_problems.extend(
                f"Unknown digest field {key!r}." for key in sorted(unknown_digests, key=repr)
            )
            return schema_problems
        for key in sorted(expected_digest_keys):
            if d[key] != digest(receipt[key]):
                problems.append(f"Digest mismatch for {key}.")
        module = load_module(copy.deepcopy(receipt["module"]))
        graph = _resolve_graph(module, receipt["graph"])
        declared = next(g for g in module["graphs"] if g["name"] == graph).get("ensures", [])
        if v2 and not declared:
            problems.append("A 0.2 receipt requires a graph with ensures.")
            return problems
        if not v2 and declared:
            problems.append("The graph has ensures; its receipt must be nova.receipt/0.2.")
        for backend, run in (("interpreter", execute_module), ("python", execute_module_compiled)):
            if v2:
                got, verdicts = _verdict_run(module, graph, receipt["inputs"], run)
                if digest(_contracts_block(list(declared), verdicts)) != digest(receipt["contracts"]):
                    problems.append(f"Contract verdicts do not reproduce on the {backend} backend.")
            else:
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


def _parse_inputs(items: list[str]) -> dict:
    """Parse repeatable CLI inputs without silently replacing duplicate names."""
    inputs = {}
    for item in items:
        name, value = _parse_input(item)
        if name in inputs:
            raise NovaError(f"Duplicate --input {name!r}.")
        inputs[name] = value
    return inputs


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
            receipt = make_receipt(args.module, args.graph, _parse_inputs(args.input))
            print(json.dumps(receipt, indent=2, sort_keys=True))
            return 0
        with open(args.receipt, encoding="utf-8") as handle:
            receipt = json.load(handle, object_pairs_hook=_unique_json_object)
        problems = verify_receipt(receipt)
    except (NovaError, OSError, ValueError, RecursionError) as exc:
        print(f"NOVA error: {exc}", file=sys.stderr)
        return 2
    if problems:
        for p in problems:
            print(f"FAIL: {p}", file=sys.stderr)
        return 1
    outcome = contract_outcome(receipt)
    note = {"none": "no contracts were checked (unchecked)", "holds": "all ensures hold",
            "violated": "an ensure is VIOLATED: this reproducibly refutes the program's own claim"}[outcome]
    print(f"VERIFIED: receipt reproduces on both backends; {note}.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
