"""Verifiable execution receipts (experimental).

A receipt records a module, a graph, its inputs and the result, plus SHA-256 digests over
canonical JSON. ``verify_receipt`` re-executes the embedded module on BOTH backends and
checks that every digest and result reproduces.

What this proves (bounded): for a pure graph, the claimed result is reproducible from the
embedded program and inputs under NOVA's deterministic semantics. For an effectful graph
(v0.3), the receipt records declared `trustedBase` identities and explicit per-step
`assumptions` (for example core.i32.trace under a host-granted capability); effect
outcomes are assumed/trusted host behavior, not verified by replay.

What it does NOT prove: who made the receipt (no signature), that the program matches a
stated hypothesis, host honesty, or correctness of external effect outcomes. v0.1/v0.2
receipts remain valid for graphs that need no capabilities.
"""
import argparse
import os
import stat
import copy
import hashlib
import json
import platform
import sys
import tempfile
from typing import Any

from .errors import ErrorCategory, ErrorCode
from .core import (
    Capability,
    NovaError,
    OP_EFFECTS,
    SOURCE_OPS,
    _unique_json_object,
    default_graph_name,
    execute_module,
    load_module,
    validate_module,
)
from .platform_ops import DATABASE_AUTHORITY, NETWORK_AUTHORITY
from .pybackend import execute_module_compiled
from .json_limits import preflight_json_tokens

FORMAT = "nova.receipt/0.1"
FORMAT_V2 = "nova.receipt/0.2"
FORMAT_V3 = "nova.receipt/0.3"
ENSURE_PREFIX = "ensure:"
TRUSTED_BASE_FIELDS = ("validator", "numericKernel", "runtime")
TRUSTED_BASE_ENTRY_FIELDS = ("name", "version")
ASSUMPTION_FIELDS = ("node", "op", "effects", "assumption")
EFFECT_ASSUMPTION = (
    "the declared capability is validated; deterministic in-memory replay stubs "
    "stand in for effects and perform no external host I/O"
)
LEGACY_EFFECT_ASSUMPTION = (
    "host grants the declared capability and executes the effect; "
    "external effect output is outside this receipt"
)
MAX_RECEIPT_BYTES = 64 * 1024 * 1024
SIGNED_FORMAT = "nova.signed-receipt/0.1"
SIGNATURE_SCHEME = "hmac-sha256"


def trusted_base() -> dict[str, dict[str, str]]:
    """Identities of the validator, numeric kernel, and runtime that produced a v0.3 receipt."""
    return {
        "validator": {"name": "nova.reference.validator", "version": "0.1.0"},
        "numericKernel": {"name": "nova.numeric", "version": "0.1.0"},
        "runtime": {
            "name": platform.python_implementation().lower(),
            "version": platform.python_version(),
        },
    }


def _effect_nodes(module: dict, graph: str) -> list[dict[str, Any]]:
    g = next(item for item in module["graphs"] if item["name"] == graph)
    steps = []
    for node in g.get("nodes", []):
        spec = OP_EFFECTS.get(node.get("op"))
        if spec:
            steps.append({
                "node": node["id"],
                "op": node["op"],
                "effects": list(spec["effects"]),
                "assumption": EFFECT_ASSUMPTION,
            })
    steps.sort(key=lambda item: item["node"])
    return steps


def _noop_grants(module: dict, graph: str) -> dict[str, Capability]:
    """Create per-receipt inert handles; external effects are simulated, never executed."""
    g = next(item for item in module["graphs"] if item["name"] == graph)
    grants: dict[str, Capability] = {}
    for name, authority in g.get("capabilities", {}).items():
        grant = Capability(authority)
        # platform_ops recognizes this private host-only marker and uses a
        # deterministic in-memory implementation for receipt replay.
        grant.receipt_replay = True
        grant.receipt_state = {}
        grants[name] = grant
    return grants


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


def _verdict_run(module: dict, graph: str, inputs: dict, run,
                 capabilities: dict[str, Capability] | None = None) -> tuple[dict, dict]:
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
    if capabilities is not None:
        got = run(view, graph, dict(capabilities), dict(inputs))
    else:
        got = run(view, graph, {}, dict(inputs))
    verdicts = {node_id: got.pop(ENSURE_PREFIX + node_id) for node_id in ensures}
    return got, verdicts


def _contracts_block(ensures: list, verdicts: dict) -> dict:
    holds = all(verdicts[i] is True for i in ensures)
    return {"ensures": ensures, "verdicts": verdicts, "outcome": "holds" if holds else "violated"}


def contract_outcome(receipt: dict) -> str:
    """'none' (no contracts were checked: unchecked), 'holds' or 'violated'. Meaningful only after verify."""
    if isinstance(receipt, dict) and receipt.get("format") in (FORMAT_V2, FORMAT_V3) and "contracts" in receipt:
        return str(receipt["contracts"]["outcome"])
    return "none"


def make_receipt(source, graph: str | None = None, inputs: dict | None = None) -> dict:
    module = load_module(source)
    orders = validate_module(module)
    graph = _resolve_graph(module, graph)
    inputs = dict(inputs or {})
    selected_graph = next(g for g in module["graphs"] if g["name"] == graph)
    ensures = selected_graph.get("ensures", [])
    has_effects = bool(selected_graph.get("capabilities"))
    if any(node.get("op") in SOURCE_OPS for node in selected_graph.get("nodes", [])):
        raise NovaError("This receipt format cannot record clock or random providers; "
                        "use nova.services.make_provided_receipt.",
                        code=ErrorCode.INVALID_INPUT, category=ErrorCategory.VALIDATION)
    if has_effects:
        grants = _noop_grants(module, graph)
        assumptions = _effect_nodes(module, graph)
        base = trusted_base()

        def run_v3(view, selected, caps, supplied):
            return execute_module(view, selected, caps, supplied, _orders=orders)

        if ensures:
            result, verdicts = _verdict_run(module, graph, inputs, run_v3, grants)
            block = _contracts_block(list(ensures), verdicts)
            receipt = {
                "format": FORMAT_V3, "graph": graph, "module": module, "inputs": inputs,
                "result": result, "contracts": block, "trustedBase": base, "assumptions": assumptions,
                "digests": {},
                "backends": ["interpreter", "python"],
            }
            keys = ("module", "inputs", "result", "contracts", "trustedBase", "assumptions")
        else:
            result = execute_module(copy.deepcopy(module), graph, grants, inputs, _orders=orders)
            receipt = {
                "format": FORMAT_V3, "graph": graph, "module": module, "inputs": inputs,
                "result": result, "trustedBase": base, "assumptions": assumptions,
                "digests": {},
                "backends": ["interpreter", "python"],
            }
            keys = ("module", "inputs", "result", "trustedBase", "assumptions")
        receipt["digests"] = {key: digest(receipt[key]) for key in keys}
        return receipt
    if ensures:
        def run_validated(view, selected, caps, supplied):
            return execute_module(view, selected, {}, supplied, _orders=orders)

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


def _identity_problems(label: str, value: Any) -> list[str]:
    if not isinstance(value, dict) or set(value) != set(TRUSTED_BASE_ENTRY_FIELDS):
        return [f"trustedBase.{label} must be an object with exactly name and version."]
    problems = []
    for field in TRUSTED_BASE_ENTRY_FIELDS:
        item = value[field]
        if not isinstance(item, str) or not item.strip() or len(item) > 256:
            problems.append(f"trustedBase.{label}.{field} must be a non-empty string of at most 256 characters.")
    return problems


def _trusted_base_problems(value: Any) -> list[str]:
    if not isinstance(value, dict) or set(value) != set(TRUSTED_BASE_FIELDS):
        return ["'trustedBase' must be an object with exactly validator, numericKernel, and runtime."]
    problems: list[str] = []
    for field in TRUSTED_BASE_FIELDS:
        problems.extend(_identity_problems(field, value[field]))
    return problems


def _assumption_problems(value: Any) -> list[str]:
    if not isinstance(value, list):
        return ["'assumptions' must be an array."]
    problems: list[str] = []
    for index, item in enumerate(value):
        where = f"assumptions[{index}]"
        if not isinstance(item, dict) or set(item) != set(ASSUMPTION_FIELDS):
            problems.append(f"{where} must be an object with exactly node, op, effects, and assumption.")
            continue
        if not isinstance(item["node"], str) or not item["node"].strip() or len(item["node"]) > 256:
            problems.append(f"{where}.node must be a non-empty string of at most 256 characters.")
        if not isinstance(item["op"], str) or item["op"] not in OP_EFFECTS:
            problems.append(f"{where}.op must be a known effectful operation.")
        effects = item["effects"]
        if (not isinstance(effects, list) or not all(isinstance(effect, str) for effect in effects)
                or effects != list(OP_EFFECTS.get(item["op"], {}).get("effects", ()))):
            problems.append(f"{where}.effects must match the operation's declared effects.")
        if item["assumption"] not in (EFFECT_ASSUMPTION, LEGACY_EFFECT_ASSUMPTION):
            problems.append(f"{where}.assumption must be a recognized receipt effect assumption.")
    return problems


def _normalize_legacy_assumptions(value: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Normalize pre-isolation wording for semantic comparison without mutating the receipt."""
    return [
        ({**item, "assumption": EFFECT_ASSUMPTION}
         if isinstance(item, dict) and item.get("assumption") == LEGACY_EFFECT_ASSUMPTION
         else item)
        for item in value
    ]


def verify_receipt(receipt: Any) -> list[str]:
    """Return a list of problems; an empty list means the receipt reproduces."""
    problems: list[str] = []
    try:
        fmt = receipt.get("format") if isinstance(receipt, dict) else None
        v1, v2, v3 = fmt == FORMAT, fmt == FORMAT_V2, fmt == FORMAT_V3
        if not (v1 or v2 or v3):
            return [f"Not a {FORMAT}, {FORMAT_V2}, or {FORMAT_V3} receipt."]
        allowed = {"format", "graph", "module", "inputs", "result", "digests", "backends", "contracts"}
        if v3:
            allowed |= {"trustedBase", "assumptions"}
        unknown = sorted(k for k in receipt if k not in allowed)
        if unknown:
            return [f"Unknown receipt field {k!r}." for k in unknown]
        required = ["graph", "module", "inputs", "result", "digests", "backends"]
        if v2:
            required.append("contracts")
        if v3:
            required.extend(("trustedBase", "assumptions"))
        for key in required:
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
        if v1 and "contracts" in receipt:
            return ["A 0.1 receipt cannot carry contract verdicts."]
        if not v1 and not v3 and not isinstance(receipt["contracts"], dict):
            return ["'contracts' must be an object."]
        if v3 and "contracts" in receipt and not isinstance(receipt["contracts"], dict):
            return ["'contracts' must be an object."]
        if v3:
            schema_problems = _trusted_base_problems(receipt["trustedBase"])
            schema_problems.extend(_assumption_problems(receipt["assumptions"]))
            if schema_problems:
                return schema_problems
        d = receipt["digests"]
        if not isinstance(d, dict):
            return ["'digests' must be an object."]
        expected_digest_keys = {"module", "inputs", "result"}
        if "contracts" in receipt:
            expected_digest_keys.add("contracts")
        if v3:
            expected_digest_keys |= {"trustedBase", "assumptions"}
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
        if v1 and declared:
            problems.append("The graph has ensures; its receipt must be nova.receipt/0.2.")
        if v3:
            if declared and "contracts" not in receipt:
                problems.append("A 0.3 receipt for a graph with ensures must carry contracts.")
                return problems
            if not declared and "contracts" in receipt:
                problems.append("A 0.3 receipt may carry contracts only for a graph with ensures.")
                return problems
            expected_assumptions = _effect_nodes(module, graph)
            if canonical(_normalize_legacy_assumptions(receipt["assumptions"])) != canonical(expected_assumptions):
                problems.append("Trusted assumptions do not match the effectful steps of the graph.")
        for backend, run in (("interpreter", execute_module), ("python", execute_module_compiled)):
            # Each verifier backend receives a fresh, isolated in-memory capability state.
            grants = _noop_grants(module, graph) if v3 else None
            if v3:
                if "contracts" in receipt:
                    got, verdicts = _verdict_run(module, graph, receipt["inputs"], run, grants)
                    if digest(_contracts_block(list(declared), verdicts)) != digest(receipt["contracts"]):
                        problems.append(f"Contract verdicts do not reproduce on the {backend} backend.")
                else:
                    got = run(copy.deepcopy(module), graph, grants, receipt["inputs"])
            elif v2:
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
        preflight_json_tokens(raw, f"--input {name}")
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
        if not hasattr(os, "O_NOFOLLOW") or not hasattr(os, "O_NONBLOCK"):
            raise NovaError("This host cannot safely open receipt files; refusing verification.")
        descriptor = os.open(
            args.receipt,
            os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK,
        )
        try:
            file_info = os.fstat(descriptor)
            if not stat.S_ISREG(file_info.st_mode):
                raise NovaError("Receipt input must be a regular file; symlinks and special files are rejected.")
            with os.fdopen(descriptor, "rb", closefd=False) as handle:
                raw = handle.read(MAX_RECEIPT_BYTES + 1)
        finally:
            os.close(descriptor)
        if len(raw) > MAX_RECEIPT_BYTES:
            raise NovaError(f"Receipt file exceeds {MAX_RECEIPT_BYTES} bytes.")
        try:
            text = raw.decode("utf-8")
            preflight_json_tokens(text, "receipt")
            receipt = json.loads(
                text, object_pairs_hook=_unique_json_object
            )
        except (UnicodeDecodeError, ValueError, RecursionError) as exc:
            raise NovaError(f"Invalid receipt JSON: {type(exc).__name__}.") from None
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


def _hmac_hex(key: bytes, message: bytes) -> str:
    import hmac
    return hmac.new(key, message, hashlib.sha256).hexdigest()


def sign_receipt(receipt: dict[str, Any], *, key: bytes, key_id: str) -> dict[str, Any]:
    """Return an optional signed-receipt wrapper (experimental).

    This proves possession of the HMAC key for this receipt digest; it does NOT prove
    public-key identity, host honesty, or scientific truth. Key management is external.
    """
    if not isinstance(receipt, dict):
        raise NovaError("receipt must be an object")
    if not isinstance(key, (bytes, bytearray)) or not key:
        raise NovaError("signature key must be non-empty bytes")
    if not isinstance(key_id, str) or not key_id.strip():
        raise NovaError("key_id must be a non-empty string")
    # sign canonical receipt bytes
    msg = canonical(receipt).encode("ascii")
    sig = _hmac_hex(bytes(key), msg)
    return {
        "format": SIGNED_FORMAT,
        "scheme": SIGNATURE_SCHEME,
        "key_id": key_id,
        "receipt_digest": hashlib.sha256(msg).hexdigest(),
        "signature": sig,
        "receipt": copy.deepcopy(receipt),
    }


def verify_receipt_signature(signed: Any, *, key: bytes) -> list[str]:
    """Verify optional HMAC signature wrapper. Empty list means signature is valid."""
    problems: list[str] = []
    if not isinstance(signed, dict):
        return ["signed receipt must be an object"]
    if signed.get("format") != SIGNED_FORMAT:
        return ["receipt is not signed"]
    allowed_fields = {"format", "scheme", "key_id", "receipt_digest", "signature", "receipt"}
    unknown_fields = sorted(set(signed) - allowed_fields)
    if unknown_fields:
        return [f"Unknown signed receipt field {field!r}." for field in unknown_fields]
    missing_fields = sorted(allowed_fields - set(signed))
    if missing_fields:
        return [f"Missing signed receipt field {field!r}." for field in missing_fields]
    if signed.get("scheme") != SIGNATURE_SCHEME:
        problems.append("unsupported signature scheme")
    if not isinstance(signed.get("key_id"), str) or not signed["key_id"].strip():
        problems.append("key_id must be a non-empty string")
    if not isinstance(key, (bytes, bytearray)) or not key:
        problems.append("signature key must be non-empty bytes")
        return problems
    receipt = signed.get("receipt")
    if not isinstance(receipt, dict):
        problems.append("receipt must be an object")
        return problems
    try:
        msg = canonical(receipt).encode("ascii")
    except (NovaError, TypeError, ValueError):
        return ["receipt is not canonically serialisable"]
    expected_digest = hashlib.sha256(msg).hexdigest()
    if signed.get("receipt_digest") != expected_digest:
        problems.append("receipt_digest mismatch")
    expected = _hmac_hex(bytes(key), msg)
    got = signed.get("signature")
    if not isinstance(got, str) or not hmac_compare(got, expected):
        problems.append("signature mismatch")
    return problems


def hmac_compare(a: str, b: str) -> bool:
    import hmac
    return hmac.compare_digest(a, b)
