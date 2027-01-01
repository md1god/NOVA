#!/usr/bin/env python3
"""Independent receipt verifier prototype (S0-4 direction).

This is a STANDALONE artifact. It intentionally does NOT import the `nova`
package and does NOT share NOVA semantic helper code.

Scope (minimal, honest):
- canonical JSON serialization + SHA-256 digest (black-box compatible with
  observed NOVA receipt behavior for the supported JSON data types)
- structural receipt checks (format, required/unknown fields, backends,
  digest presence/values, basic schema shape)
- tiny replay for a narrow op subset: core.input, core.const,
  core.i32.add.checked, core.i32.gt, core.i32.trace (passthrough), and
  simple ensure/require contract evaluation over boolean node values

Independence limits (C13): same language (Python) and same observable receipt
format are used, but this shares no NOVA semantic helper code. It is NOT a
full independent implementation, NOT a second semantic oracle, and NOT
sufficient to close S0-1 or S0-4. Unsupported modules/ops are reported as
unsupported rather than guessed.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import sys
from pathlib import Path
from typing import Any

SUPPORTED_FORMATS = {"nova.receipt/0.1", "nova.receipt/0.2", "nova.receipt/0.3"}
EXPECTED_BACKENDS = ["interpreter", "python"]
MAX_RECEIPT_BYTES = 64 * 1024 * 1024
MAX_JSON_TOKENS = 500_000
MAX_RECEIPT_FILES = 10_000
EFFECT_ASSUMPTION = (
    "the declared capability is validated; deterministic in-memory replay stubs "
    "stand in for effects and perform no external host I/O"
)
LEGACY_EFFECT_ASSUMPTION = (
    "host grants the declared capability and executes the effect; "
    "external effect output is outside this receipt"
)

# Top-level fields allowed per format (based on observed receipt surface).
COMMON_FIELDS = {"format", "graph", "module", "inputs", "result", "digests", "backends"}
ALLOWED_FIELDS = {
    "nova.receipt/0.1": set(COMMON_FIELDS),
    "nova.receipt/0.2": set(COMMON_FIELDS) | {"contracts"},
    "nova.receipt/0.3": set(COMMON_FIELDS) | {"trustedBase", "assumptions", "contracts"},
}
DIGEST_KEYS = {
    "nova.receipt/0.1": {"module", "inputs", "result"},
    "nova.receipt/0.2": {"module", "inputs", "result", "contracts"},
    "nova.receipt/0.3_base": {"module", "inputs", "result", "trustedBase", "assumptions"},
    "nova.receipt/0.3_contracts": {"module", "inputs", "result", "trustedBase", "assumptions", "contracts"},
}


class CanonicalError(ValueError):
    pass


def _reject_bad_floats(value: Any) -> None:
    if isinstance(value, float):
        if math.isnan(value) or math.isinf(value):
            raise CanonicalError(
                f"Value is not canonically serialisable: Out of range float values are not JSON compliant: {value}"
            )
        return
    if isinstance(value, dict):
        for k, v in value.items():
            if not isinstance(k, str):
                raise CanonicalError("Object keys must be strings")
            _reject_bad_floats(v)
        return
    if isinstance(value, list):
        for item in value:
            _reject_bad_floats(item)
        return
    if isinstance(value, (str, int, bool)) or value is None:
        return
    # Non-JSON-native types are rejected.
    raise CanonicalError(f"Value is not canonically serialisable: {type(value).__name__}")


def canonical(value: Any) -> str:
    """Canonical JSON encoding (minimal independent implementation).

    Matches the observed NOVA behavior needed for receipt digests:
    - sorted object keys
    - compact separators (',' ':')
    - UTF-8 text preserved (ensure_ascii=False)
    - rejects NaN/Inf
    """
    _reject_bad_floats(value)
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def sha256_hex(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def digest(value: Any) -> str:
    return sha256_hex(canonical(value))


def _is_object(value: Any) -> bool:
    return isinstance(value, dict)


def _preflight_json_tokens(text: str) -> None:
    """Bound JSON structure before parsing without importing NOVA implementation code."""
    tokens = 0
    index = 0
    whitespace = " \t\r\n"
    delimiters = whitespace + ",:]}"

    while index < len(text):
        char = text[index]
        if char in delimiters:
            index += 1
            continue

        tokens += 1
        if char == '"':
            index += 1
            while index < len(text):
                current = text[index]
                if current == "\\":
                    index += 2
                elif current == '"':
                    index += 1
                    break
                else:
                    index += 1
        elif char in "[{":
            index += 1
        else:
            while index < len(text) and text[index] not in delimiters:
                index += 1

        if tokens > MAX_JSON_TOKENS:
            raise ValueError(f"JSON exceeds token limit of {MAX_JSON_TOKENS}")

def _read_json_text(path: Path) -> str:
    with path.open("rb") as handle:
        raw = handle.read(MAX_RECEIPT_BYTES + 1)
    if len(raw) > MAX_RECEIPT_BYTES:
        raise ValueError(f"receipt exceeds {MAX_RECEIPT_BYTES} bytes")
    return raw.decode("utf-8")


def _collect_receipt_paths(root: Path, pattern: str) -> list[Path] | None:
    paths = []
    for path in root.rglob(pattern):
        paths.append(path)
        if len(paths) > MAX_RECEIPT_FILES:
            return None
    return sorted(paths)


def _load_json_strict(text: str) -> Any:
    """Parse JSON while rejecting duplicate object keys."""

    def object_pairs_hook(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
        out: dict[str, Any] = {}
        for key, value in pairs:
            if key in out:
                raise ValueError(f"Duplicate JSON object key {key!r}.")
            out[key] = value
        return out

    _preflight_json_tokens(text)
    return json.loads(text, object_pairs_hook=object_pairs_hook)


def _problem_list(value: Any) -> list[str]:
    return [p for p in value if isinstance(p, str)]


def _get_graph(module: Any, graph_name: Any) -> tuple[dict[str, Any] | None, list[str]]:
    problems: list[str] = []
    if not _is_object(module):
        return None, ["'module' must be an object."]
    if module.get("format") != "nova.graph/0.1":
        problems.append("Unsupported or missing module format.")
    graphs = module.get("graphs")
    if not isinstance(graphs, list) or not graphs:
        problems.append("'module.graphs' must be a non-empty list.")
        return None, problems
    if not isinstance(graph_name, str) or not graph_name:
        problems.append("'graph' must be a non-empty string.")
        return None, problems
    match = None
    for g in graphs:
        if not _is_object(g):
            problems.append("Each graph must be an object.")
            continue
        if g.get("name") == graph_name:
            match = g
    if match is None:
        problems.append(f"Graph {graph_name!r} not found in module.")
    return match, problems


def _resolve_ref(ref: Any, env: dict[str, Any]) -> Any:
    if not isinstance(ref, str) or "." not in ref:
        raise ValueError(f"Unsupported ref {ref!r}")
    node_id, port = ref.split(".", 1)
    if node_id not in env or port not in env[node_id]:
        raise ValueError(f"Unresolved ref {ref!r}")
    return env[node_id][port]


def _i32(value: Any) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError("expected i32 int")
    if value < -(2**31) or value > 2**31 - 1:
        raise ValueError("i32 out of range")
    return value


def _replay_graph(graph: dict[str, Any], inputs: dict[str, Any]) -> tuple[dict[str, Any] | None, list[str], list[dict[str, Any]]]:
    """Replay a tiny supported subset. Returns (result, problems, assumptions_seen)."""
    problems: list[str] = []
    nodes = graph.get("nodes")
    outputs = graph.get("outputs")
    if not isinstance(nodes, list) or not _is_object(outputs):
        return None, ["Graph nodes/outputs malformed for replay."], []

    env: dict[str, dict[str, Any]] = {}
    assumptions_seen: list[dict[str, Any]] = []

    for node in nodes:
        if not _is_object(node):
            return None, ["Graph node must be an object."], []
        op = node.get("op")
        node_id = node.get("id")
        attrs = node.get("attributes") if _is_object(node.get("attributes")) else {}
        inps = node.get("inputs") if _is_object(node.get("inputs")) else {}
        if not isinstance(node_id, str):
            return None, ["Node id must be a string."], []

        try:
            if op == "core.input":
                if node_id not in inputs:
                    return None, [f"Missing input {node_id!r}."], []
                env[node_id] = {"value": inputs[node_id]}
            elif op == "core.const":
                if "value" not in attrs:
                    return None, [f"Const node {node_id!r} missing value."], []
                env[node_id] = {"value": attrs["value"]}
            elif op == "core.i32.add.checked":
                left = _i32(_resolve_ref(inps.get("left"), env))
                right = _i32(_resolve_ref(inps.get("right"), env))
                res = left + right
                if res < -(2**31) or res > 2**31 - 1:
                    return None, [f"i32 overflow in node {node_id!r}."], []
                env[node_id] = {"value": res}
            elif op == "core.i32.sub.checked":
                left = _i32(_resolve_ref(inps.get("left"), env))
                right = _i32(_resolve_ref(inps.get("right"), env))
                res = left - right
                if res < -(2**31) or res > 2**31 - 1:
                    return None, [f"i32 overflow in node {node_id!r}."], []
                env[node_id] = {"value": res}
            elif op == "core.i32.mul.checked":
                left = _i32(_resolve_ref(inps.get("left"), env))
                right = _i32(_resolve_ref(inps.get("right"), env))
                res = left * right
                if res < -(2**31) or res > 2**31 - 1:
                    return None, [f"i32 overflow in node {node_id!r}."], []
                env[node_id] = {"value": res}
            elif op == "core.i32.gt":
                left = _i32(_resolve_ref(inps.get("left"), env))
                right = _i32(_resolve_ref(inps.get("right"), env))
                env[node_id] = {"value": left > right}
            elif op == "core.i32.eq":
                left = _i32(_resolve_ref(inps.get("left"), env))
                right = _i32(_resolve_ref(inps.get("right"), env))
                env[node_id] = {"value": left == right}
            elif op == "core.i32.trace":
                val = _i32(_resolve_ref(inps.get("value"), env))
                env[node_id] = {"value": val}
                assumptions_seen.append({
                    "node": node_id,
                    "op": "core.i32.trace",
                    "effects": ["trace.write"],
                    "assumption": EFFECT_ASSUMPTION,
                })
            else:
                return None, [f"Replay unsupported for op {op!r} (node {node_id!r})."], []
        except Exception as e:
            return None, [f"Replay error at node {node_id!r}: {e}"], []

    # Evaluate ensures/requires if present (minimal support: boolean node refs by node id).
    # In NOVA text these are ensure/require statements; in graph JSON they may be
    # represented as ensures/requires lists. We only support a simple form.
    for key in ("requires", "ensures"):
        conds = graph.get(key, [])
        if conds is None:
            conds = []
        if not isinstance(conds, list):
            return None, [f"Graph {key} must be a list when present."], []
        for cond in conds:
            # Accept either a plain node id string or an object with "node".
            node_ref = cond if isinstance(cond, str) else (cond.get("node") if _is_object(cond) else None)
            if not isinstance(node_ref, str):
                return None, [f"Unsupported {key} form; replay cannot verify contract."], []
            if node_ref not in env or "value" not in env[node_ref]:
                return None, [f"Contract references unknown node {node_ref!r}."], []
            val = env[node_ref]["value"]
            if not isinstance(val, bool):
                return None, [f"Contract node {node_ref!r} is not boolean."], []
            if key == "requires" and not val:
                # A failed precondition aborts execution; no receipt can certify a result.
                return None, [f"Precondition failed for node {node_ref!r}."], []
            # Ensure failures are recorded as verdicts in v0.2/v0.3 receipts.

    result: dict[str, Any] = {}
    for name, ref in outputs.items():
        if not isinstance(name, str):
            return None, ["Output name must be string."], []
        try:
            result[name] = _resolve_ref(ref, env)
        except Exception as e:
            return None, [f"Bad output {name!r}: {e}"], []
    return result, problems, assumptions_seen


def _compute_contracts(graph: dict[str, Any], env_result: dict[str, Any] | None, inputs: dict[str, Any]) -> tuple[dict[str, Any] | None, list[str]]:
    """Compute simple contract verdicts for supported graphs.

    Only supports ensure/require entries that are node-id strings or {"node": id}.
    Returns (contracts_obj_or_None, problems). None means no contracts declared.
    """
    # We need to evaluate conditions. Re-run replay logic minimally by evaluating graph ourselves.
    # Easier: do a local evaluation that also returns env.
    nodes = graph.get("nodes")
    if not isinstance(nodes, list):
        return None, ["Graph nodes malformed."]
    env: dict[str, dict[str, Any]] = {}
    for node in nodes:
        if not _is_object(node):
            return None, ["Graph node must be an object."]
        op = node.get("op")
        node_id = node.get("id")
        attrs = node.get("attributes") if _is_object(node.get("attributes")) else {}
        inps = node.get("inputs") if _is_object(node.get("inputs")) else {}
        if not isinstance(node_id, str):
            return None, ["Node id must be a string."]
        try:
            if op == "core.input":
                if node_id not in inputs:
                    return None, [f"Missing input {node_id!r}."]
                env[node_id] = {"value": inputs[node_id]}
            elif op == "core.const":
                env[node_id] = {"value": attrs.get("value")}
            elif op == "core.i32.add.checked":
                left = _i32(_resolve_ref(inps.get("left"), env))
                right = _i32(_resolve_ref(inps.get("right"), env))
                res = left + right
                if res < -(2**31) or res > 2**31 - 1:
                    return None, [f"i32 overflow in node {node_id!r}."]
                env[node_id] = {"value": res}
            elif op == "core.i32.sub.checked":
                left = _i32(_resolve_ref(inps.get("left"), env))
                right = _i32(_resolve_ref(inps.get("right"), env))
                res = left - right
                if res < -(2**31) or res > 2**31 - 1:
                    return None, [f"i32 overflow in node {node_id!r}."]
                env[node_id] = {"value": res}
            elif op == "core.i32.mul.checked":
                left = _i32(_resolve_ref(inps.get("left"), env))
                right = _i32(_resolve_ref(inps.get("right"), env))
                res = left * right
                if res < -(2**31) or res > 2**31 - 1:
                    return None, [f"i32 overflow in node {node_id!r}."]
                env[node_id] = {"value": res}
            elif op == "core.i32.gt":
                left = _i32(_resolve_ref(inps.get("left"), env))
                right = _i32(_resolve_ref(inps.get("right"), env))
                env[node_id] = {"value": left > right}
            elif op == "core.i32.eq":
                left = _i32(_resolve_ref(inps.get("left"), env))
                right = _i32(_resolve_ref(inps.get("right"), env))
                env[node_id] = {"value": left == right}
            elif op == "core.i32.trace":
                val = _i32(_resolve_ref(inps.get("value"), env))
                env[node_id] = {"value": val}
            else:
                return None, [f"Replay unsupported for op {op!r} (node {node_id!r})."]
        except Exception as e:
            return None, [f"Replay error at node {node_id!r}: {e}"]

    def eval_conds(key: str) -> tuple[dict[str, bool] | None, list[str]]:
        conds = graph.get(key)
        if conds is None:
            return None, []
        if not isinstance(conds, list):
            return None, [f"Graph {key} must be a list when present."]
        if len(conds) == 0:
            return {}, []
        out: dict[str, bool] = {}
        for cond in conds:
            node_ref = cond if isinstance(cond, str) else (cond.get("node") if _is_object(cond) else None)
            if not isinstance(node_ref, str):
                return None, [f"Unsupported {key} form; replay cannot verify contract."]
            if node_ref not in env or "value" not in env[node_ref]:
                return None, [f"Contract references unknown node {node_ref!r}."]
            v = env[node_ref]["value"]
            if not isinstance(v, bool):
                return None, [f"Contract node {node_ref!r} is not boolean."]
            out[node_ref] = v
        return out, []

    requires, p1 = eval_conds("requires")
    ensures, p2 = eval_conds("ensures")
    problems = p1 + p2
    if problems:
        return None, problems
    if requires is None and ensures is None:
        return None, []
    # Normalize to empty dicts for absent-but-contracts-present cases.
    req = requires if requires is not None else {}
    ens = ensures if ensures is not None else {}
    all_ok = all(req.values()) and all(ens.values())
    any_req_fail = any(not v for v in req.values())
    any_ens_fail = any(not v for v in ens.values())
    if any_req_fail:
        outcome = "violated"  # requirement failure
    elif any_ens_fail:
        outcome = "violated"
    else:
        outcome = "holds"
    # Represent in a simple form. The exact NOVA shape may vary; we preserve what
    # we can verify by comparing against receipt's declared contracts digest/value.
    # Caller will compare.
    return {"requires": req, "ensures": ens, "outcome": outcome}, []


def _verify_receipt_impl(receipt: Any) -> tuple[list[str], list[str]]:
    """Return (problems, notes). notes may include replay-skip info."""
    problems: list[str] = []
    notes: list[str] = []
    if not _is_object(receipt):
        return ["Receipt must be a JSON object."], notes

    fmt = receipt.get("format")
    if fmt not in SUPPORTED_FORMATS:
        return [f"Unsupported receipt format {fmt!r}."], notes

    # Unknown top-level fields (sorted for determinism).
    allowed = ALLOWED_FIELDS[fmt]
    unknown = sorted(set(receipt.keys()) - allowed)
    for name in unknown:
        problems.append(f"Unknown receipt field {name!r}.")
    if problems:
        return problems, notes

    # Required fields.
    required = ["format", "graph", "module", "inputs", "result", "digests", "backends"]
    if fmt == "nova.receipt/0.3":
        required += ["trustedBase", "assumptions"]
    for name in required:
        if name not in receipt:
            problems.append(f"Missing field {name!r}.")
    if problems:
        return problems, notes

    # backends
    if receipt.get("backends") != EXPECTED_BACKENDS:
        problems.append("'backends' must be exactly ['interpreter', 'python'].")
        return problems, notes

    # Basic types
    if not isinstance(receipt.get("graph"), str) or not receipt.get("graph"):
        problems.append("'graph' must be a non-empty string.")
    if not _is_object(receipt.get("module")):
        problems.append("'module' must be an object.")
    if not _is_object(receipt.get("inputs")):
        problems.append("'inputs' must be an object.")
    if not _is_object(receipt.get("result")):
        problems.append("'result' must be an object.")
    if not _is_object(receipt.get("digests")):
        problems.append("'digests' must be an object.")
    if problems:
        return problems, notes

    # Format-specific contract field rules.
    has_contracts = "contracts" in receipt
    if fmt == "nova.receipt/0.1" and has_contracts:
        return ["A 0.1 receipt cannot carry contract verdicts."], notes

    # Digest key checks.
    digests = receipt["digests"]
    if fmt == "nova.receipt/0.1":
        expected_keys = DIGEST_KEYS["nova.receipt/0.1"]
    elif fmt == "nova.receipt/0.2":
        expected_keys = DIGEST_KEYS["nova.receipt/0.2"] if has_contracts else {"module", "inputs", "result"}
    else:  # 0.3
        expected_keys = DIGEST_KEYS["nova.receipt/0.3_contracts"] if has_contracts else DIGEST_KEYS["nova.receipt/0.3_base"]

    for k in sorted(set(digests.keys()) - expected_keys):
        problems.append(f"Unknown digest field {k!r}.")
    for k in sorted(expected_keys - set(digests.keys())):
        problems.append(f"Missing digest field {k!r}.")
    if problems:
        return problems, notes

    # Digest value checks.
    for k in sorted(expected_keys):
        try:
            actual = digest(receipt[k])
        except Exception as e:
            problems.append(f"Could not compute digest for {k}: {e}")
            continue
        if digests.get(k) != actual:
            problems.append(f"Digest mismatch for {k}.")
    if problems:
        return problems, notes

    # Trusted base schema (minimal, for 0.3).
    if fmt == "nova.receipt/0.3":
        tb = receipt.get("trustedBase")
        if not _is_object(tb):
            problems.append("'trustedBase' must be an object.")
        else:
            for comp in ("validator", "numericKernel", "runtime"):
                if comp not in tb:
                    problems.append(f"Missing trustedBase field {comp!r}.")
                elif not _is_object(tb.get(comp)):
                    problems.append(f"trustedBase.{comp} must be an object.")
                else:
                    ident = tb[comp]
                    if set(ident.keys()) != {"name", "version"}:
                        problems.append(f"trustedBase.{comp} must have exactly name/version.")
                    else:
                        if not isinstance(ident.get("name"), str) or not ident["name"].strip():
                            problems.append(f"trustedBase.{comp}.name must be a non-empty string.")
                        if not isinstance(ident.get("version"), str) or not ident["version"].strip():
                            problems.append(f"trustedBase.{comp}.version must be a non-empty string.")
        assumptions = receipt.get("assumptions")
        if not isinstance(assumptions, list):
            problems.append("'assumptions' must be a list.")
        else:
            for i, a in enumerate(assumptions):
                if not _is_object(a):
                    problems.append(f"assumptions[{i}] must be an object.")
                    continue
                for field in ("node", "op", "effects", "assumption"):
                    if field not in a:
                        problems.append(f"assumptions[{i}] missing {field!r}.")
                if "node" in a and not isinstance(a["node"], str):
                    problems.append(f"assumptions[{i}].node must be a string.")
                if "op" in a and not isinstance(a["op"], str):
                    problems.append(f"assumptions[{i}].op must be a string.")
                if "effects" in a and (not isinstance(a["effects"], list) or not all(isinstance(x, str) for x in a["effects"])):
                    problems.append(f"assumptions[{i}].effects must be a list of strings.")
                if "assumption" in a and not isinstance(a["assumption"], str):
                    problems.append(f"assumptions[{i}].assumption must be a string.")
        if problems:
            return problems, notes

    # Module/graph resolution.
    graph, gproblems = _get_graph(receipt.get("module"), receipt.get("graph"))
    problems.extend(gproblems)
    if problems or graph is None:
        return problems, notes

    # Contract presence is driven by ensures, since receipt contract blocks record
    # ensure verdicts. Requires are preconditions and a failed require aborts replay.
    graph_has_ensures = isinstance(graph.get("ensures"), list) and len(graph.get("ensures", [])) > 0
    if fmt == "nova.receipt/0.1" and graph_has_ensures:
        return ["A 0.1 receipt cannot certify a graph with ensures; use nova.receipt/0.2."], notes
    if fmt == "nova.receipt/0.2" and not graph_has_ensures:
        return ["A 0.2 receipt requires a graph with ensures."], notes
    if fmt == "nova.receipt/0.3":
        # v0.3 contracts serialize ensure verdicts only. A requires-only graph
        # can validly have no contracts block: requires still abort execution.
        if has_contracts and not graph_has_ensures:
            return ["A 0.3 receipt may carry contracts only for a graph with ensures."], notes
        if graph_has_ensures and not has_contracts:
            return ["A 0.3 receipt for a graph with ensures must carry contracts."], notes
    if fmt == "nova.receipt/0.2":
        if graph_has_ensures and not has_contracts:
            problems.append("A 0.2 receipt for a graph with ensures must carry contracts.")
            return problems, notes

    # Replay (tiny subset). If unsupported, we skip replay but keep digest/structure
    # verification result. This is an explicit limitation (documented): digest match
    # alone does not prove semantic replay for unsupported op sets.
    replay_result, replay_problems, assumptions_seen = _replay_graph(graph, receipt["inputs"])
    if replay_problems:
        msg = replay_problems[0]
        if msg.startswith("Replay unsupported for op"):
            # Skip replay; digest+structure already verified.
            return problems, [f"replay skipped: {msg}"]
        problems.append("Replay failed: " + msg)
        return problems, []

    assert replay_result is not None
    if replay_result != receipt["result"]:
        problems.append("Replay result does not reproduce receipt result.")
        return problems, []

    # Contracts consistency (minimal).
    if has_contracts:
        contracts = receipt.get("contracts")
        if not _is_object(contracts):
            return ["'contracts' must be an object."], []
        # For supported subset, recompute simple contracts and compare outcome/verdict shape where possible.
        recomputed, cproblems = _compute_contracts(graph, replay_result, receipt["inputs"])
        if cproblems:
            cmsg = cproblems[0]
            if cmsg.startswith("Replay unsupported for op"):
                return problems, [f"contract replay skipped: {cmsg}"]
            problems.append("Contract replay unavailable: " + cmsg)
            return problems, []
        # If recomputed exists, compare conservatively.
        if recomputed is not None:
            expected_contract_keys = {"ensures", "verdicts", "outcome"}
            if set(contracts) != expected_contract_keys:
                problems.append("Receipt contracts must contain exactly ensures, verdicts, and outcome.")
                return problems, []
            expected_ensures = graph.get("ensures", [])
            if contracts.get("ensures") != expected_ensures:
                problems.append("Replay ensure declarations do not match receipt contracts.")
                return problems, []
            expected_verdicts = recomputed.get("ensures", {})
            actual_verdicts = contracts.get("verdicts")
            if (not _is_object(actual_verdicts)
                    or any(type(value) is not bool for value in actual_verdicts.values())
                    or actual_verdicts != expected_verdicts):
                problems.append("Replay ensure verdicts do not match receipt contracts.")
                return problems, []
            if contracts.get("outcome") != recomputed.get("outcome"):
                problems.append("Replay contract outcome does not match receipt.")
                return problems, []

    # Assumption consistency for 0.3: recomputed assumptions must match exactly.
    if fmt == "nova.receipt/0.3":
        # Receipts canonically sort declared effect assumptions by node ID.
        # Replay visits nodes in dependency order, which need not be lexical order.
        assumptions_seen.sort(key=lambda item: item["node"])
        claimed_assumptions = [
            ({**item, "assumption": EFFECT_ASSUMPTION}
             if isinstance(item, dict) and item.get("assumption") == LEGACY_EFFECT_ASSUMPTION
             else item)
            for item in receipt.get("assumptions", [])
        ]
        if assumptions_seen != claimed_assumptions:
            # This can also catch tampering that kept digest consistent? no, digest checked above.
            # But it catches semantic inconsistency.
            problems.append("Replay assumptions do not match receipt assumptions.")
            return problems, []

    return problems, []


def verify_receipt(receipt: Any) -> list[str]:
    """Verify a receipt. Returns a list of problems (empty = verified).

    This verifier is intentionally minimal. It checks structure/digests and
    replays only a tiny supported op subset.
    """
    problems, _notes = _verify_receipt_impl(receipt)
    return problems


def verify_receipt_report(receipt: Any) -> dict[str, Any]:
    """Return a structured report for CLI/check-dir use.

    status:
      - PASS: no problems (replay ran when supported)
      - SKIP: digest+structure verified, but replay was skipped (unsupported op subset)
      - FAIL: one or more problems
    """
    problems, notes = _verify_receipt_impl(receipt)
    if problems:
        return {"status": "FAIL", "problems": problems, "notes": notes}
    if notes:
        return {"status": "SKIP", "problems": [], "notes": notes}
    return {"status": "PASS", "problems": [], "notes": []}


def _cmd_verify(path: str) -> int:
    try:
        text = _read_json_text(Path(path))
    except Exception as e:
        print(f"error: could not read {path}: {e}", file=sys.stderr)
        return 2
    try:
        obj = _load_json_strict(text)
    except Exception as e:
        print(f"error: invalid JSON: {e}", file=sys.stderr)
        return 2
    report = verify_receipt_report(obj)
    status = report["status"]
    if status == "PASS":
        print(f"PASS {path}")
        return 0
    if status == "SKIP":
        reason = "; ".join(report["notes"]) if report["notes"] else "unspecified"
        print(f"SKIP {path} ({reason})")
        return 0
    print(f"FAIL {path}")
    for p in report["problems"]:
        print(f"- {p}")
    return 1


def _cmd_check_dir(dir_path: str) -> int:
    root = Path(dir_path)
    if not root.exists() or not root.is_dir():
        print(f"error: not a directory: {dir_path}", file=sys.stderr)
        return 2
    paths = _collect_receipt_paths(root, "*.receipt.json")
    if paths is None:
        print(f"error: more than {MAX_RECEIPT_FILES} receipt files under {dir_path}", file=sys.stderr)
        return 2
    if not paths:
        paths = _collect_receipt_paths(root, "*.json")
        if paths is None:
            print(f"error: more than {MAX_RECEIPT_FILES} JSON files under {dir_path}", file=sys.stderr)
            return 2
    if not paths:
        print(f"No receipt JSON files found under {dir_path}")
        return 0
    any_fail = False
    counts = {"PASS": 0, "FAIL": 0, "SKIP": 0}
    for path in paths:
        try:
            text = _read_json_text(path)
        except Exception as e:
            print(f"FAIL {path} (read error: {e})")
            counts["FAIL"] += 1
            any_fail = True
            continue
        try:
            obj = _load_json_strict(text)
        except Exception as e:
            print(f"FAIL {path} (invalid JSON: {e})")
            counts["FAIL"] += 1
            any_fail = True
            continue
        report = verify_receipt_report(obj)
        status = report["status"]
        counts[status] = counts.get(status, 0) + 1
        if status == "PASS":
            print(f"PASS {path}")
        elif status == "SKIP":
            reason = "; ".join(report["notes"]) if report["notes"] else "unspecified"
            print(f"SKIP {path} ({reason})")
        else:
            any_fail = True
            print(f"FAIL {path}")
            for p in report["problems"]:
                print(f"- {p}")
    print(f"Summary: PASS={counts['PASS']} FAIL={counts['FAIL']} SKIP={counts['SKIP']} TOTAL={sum(counts.values())}")
    return 1 if any_fail else 0


def main(argv: list[str] | None = None) -> int:
    raw = list(sys.argv[1:] if argv is None else argv)
    # Convenience alias: --check-dir DIR
    if len(raw) == 2 and raw[0] == "--check-dir":
        return _cmd_check_dir(raw[1])

    parser = argparse.ArgumentParser(prog="independent_verifier.py")
    sub = parser.add_subparsers(dest="cmd", required=True)
    p_verify = sub.add_parser("verify", help="Verify a receipt JSON file")
    p_verify.add_argument("receipt")
    p_check = sub.add_parser("check-dir", help="Scan a directory for *.json receipts and report PASS/FAIL/SKIP per file")
    p_check.add_argument("directory")
    args = parser.parse_args(raw)
    if args.cmd == "verify":
        return _cmd_verify(args.receipt)
    if args.cmd == "check-dir":
        return _cmd_check_dir(args.directory)
    parser.print_help()
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
