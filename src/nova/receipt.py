"""NOVA receipts: content-addressed attestation of one run, and independent replay.

A receipt records the SHA-256 of the canonical module, the inputs and the outputs, the resource limits,
and the trusted base. ``verify_receipt`` re-executes the module on *both* the reference interpreter and the
Python backend and fails unless every hash and every output matches. A receipt is evidence that a result is
reproducible; it is not a proof that the result is scientifically correct.

Receipts are refused for graphs that declare capabilities (effects): the grants would be unrecorded
assumptions, so v0.1 fails closed instead of attesting something it cannot replay.
"""
from __future__ import annotations

import dataclasses
import hashlib
import json
from typing import Any, Mapping

from .core import DEFAULT_LIMITS, Limits, execute_module, validate_module
from .errors import NovaError

RECEIPT_FORMAT = "nova.receipt/0.1"
NOVA_VERSION = "0.1.0"
TRUSTED_BASE = (
    "nova.core validator and reference interpreter",
    "nova.numeric kernel (IEEE-754 binary64, math.fsum, SplitMix64)",
    "CPython runtime and its math library (correctly rounded + - * / sqrt only)",
)
_BACKENDS = ("interpreter", "python")


def canonical_json(value: Any) -> str:
    """Deterministic JSON: sorted keys, no whitespace, ASCII only, NaN/Infinity forbidden."""
    try:
        return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False)
    except (TypeError, ValueError, RecursionError) as exc:
        raise NovaError(f"Value cannot be canonicalized: {str(exc)[:120]}") from exc


def sha256_of(value: Any) -> str:
    return hashlib.sha256(canonical_json(value).encode("ascii")).hexdigest()


def _select(module: dict[str, Any], graph_name: str | None) -> dict[str, Any]:
    graphs = {graph["name"]: graph for graph in module["graphs"]}
    selected = graph_name or next(iter(graphs))
    if selected not in graphs:
        raise NovaError(f"Unknown graph {selected!r}.")
    return graphs[selected]


def _run_all(module, graph_name, inputs, limits) -> dict[str, Any]:
    from .pybackend import execute_module_compiled
    results = {
        "interpreter": execute_module(module, graph_name, None, inputs, limits),
        "python": execute_module_compiled(module, graph_name, None, inputs, limits),
    }
    if canonical_json(results["interpreter"]) != canonical_json(results["python"]):
        raise NovaError("Backends disagree: interpreter and Python backend produced different outputs.")
    return results["interpreter"]


def make_receipt(module: dict[str, Any], graph_name: str | None = None,
                 inputs: Mapping[str, Any] | None = None, limits: Limits | None = None) -> dict[str, Any]:
    limits = limits or DEFAULT_LIMITS
    validate_module(module, limits)
    graph = _select(module, graph_name)
    if graph.get("capabilities"):
        raise NovaError("Receipts are not supported for graphs that declare capabilities (effects) in v0.1.")
    inputs = dict(inputs or {})
    outputs = _run_all(module, graph["name"], inputs, limits)
    body = {
        "format": RECEIPT_FORMAT,
        "nova_version": NOVA_VERSION,
        "graph": graph["name"],
        "module_sha256": sha256_of(module),
        "inputs": inputs,
        "inputs_sha256": sha256_of(inputs),
        "outputs": outputs,
        "outputs_sha256": sha256_of(outputs),
        "limits": dataclasses.asdict(limits),
        "backends": list(_BACKENDS),
        "trusted_base": list(TRUSTED_BASE),
    }
    return {**body, "receipt_sha256": sha256_of(body)}


def verify_receipt(receipt: Any, module: dict[str, Any]) -> dict[str, Any]:
    """Replay a receipt against ``module``. Returns the verified outputs or raises NovaError."""
    if not isinstance(receipt, dict) or receipt.get("format") != RECEIPT_FORMAT:
        raise NovaError(f"Unsupported or missing receipt format; expected {RECEIPT_FORMAT}.")
    required = {"format", "nova_version", "graph", "module_sha256", "inputs", "inputs_sha256", "outputs",
                "outputs_sha256", "limits", "backends", "trusted_base", "receipt_sha256"}
    if set(receipt) != required:
        raise NovaError("Receipt fields are missing or unexpected.")
    body = {key: value for key, value in receipt.items() if key != "receipt_sha256"}
    if sha256_of(body) != receipt["receipt_sha256"]:
        raise NovaError("Receipt hash mismatch: the receipt was modified.")
    if receipt["nova_version"] != NOVA_VERSION:
        raise NovaError(f"Receipt was made by NOVA {receipt['nova_version']}; this is {NOVA_VERSION}.")
    if sha256_of(module) != receipt["module_sha256"]:
        raise NovaError("Module hash mismatch: this is not the module the receipt was made for.")
    if sha256_of(receipt["inputs"]) != receipt["inputs_sha256"]:
        raise NovaError("Inputs hash mismatch.")
    if sha256_of(receipt["outputs"]) != receipt["outputs_sha256"]:
        raise NovaError("Outputs hash mismatch.")
    fields = {field.name for field in dataclasses.fields(Limits)}
    recorded = receipt["limits"]
    if not isinstance(recorded, dict) or set(recorded) != fields or not all(type(v) is int for v in recorded.values()):
        raise NovaError("Receipt limits are invalid.")
    replayed = _run_all(module, receipt["graph"], receipt["inputs"], Limits(**recorded))
    if canonical_json(replayed) != canonical_json(receipt["outputs"]):
        raise NovaError("Replay mismatch: re-execution did not reproduce the recorded outputs.")
    return replayed
