"""Small reference validator and interpreter for NOVA Core Graph v0.1.

This is an experimental semantic prototype, not a production sandbox.
"""
from __future__ import annotations

import heapq
import json
import math
import re
import traceback
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Mapping, Sequence

from . import bytes as bytes_mod, files as files_mod, int64, loops, ngram, numeric, platform_ops, refinement, regions, strings as strings_mod, uint64
from .errors import ErrorCategory, ErrorCode, NovaError
from .json_limits import preflight_json_tokens
from .limits import BudgetMeter


@dataclass(frozen=True)
class Limits:
    """Validation and selected-region execution limits for one NOVA module.

    Defaults are generous for legitimate programs and exist to bound hostile inputs.
    ``max_region_work`` is a cumulative per-run cap on selected conditional-region node visits.
    Pass a custom instance to ``validate_module``/``execute_module`` to tighten or relax them.
    """
    max_graphs: int = 64
    max_nodes_per_graph: int = 100_000
    max_total_nodes: int = 250_000
    max_identifier_length: int = 256
    max_capabilities_per_graph: int = 64
    # NOVA-Science limits (arrays and resampling tests are the only unbounded-cost operations).
    max_array_length: int = 1_000_000
    max_permutations: int = 100_000
    max_permutation_work: int = 20_000_000  # permutations x sample size
    max_matrix_work: int = 20_000_000  # transpose cells or matrix multiply scalar products
    max_region_work: int = 5_000_000  # cumulative selected conditional-region node visits per run


DEFAULT_LIMITS = Limits()


def _unique_json_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    """Build one JSON object and reject ambiguous repeated member names."""
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise NovaError(f"Duplicate JSON object key {key!r}.")
        result[key] = value
    return result


# Closed schema: an unknown field might be meant to carry semantics, so it is rejected, never ignored.
MODULE_KEYS = {"format", "module", "graphs"}
GRAPH_KEYS = {"name", "nodes", "outputs", "capabilities", "requires", "ensures", "adjusted_only"}

# Operations whose result is an unadjusted p-value, and operations that turn p-values into adjusted ones.
RAW_P_OPS = {"core.stats.permutation_test.corr", "core.stats.permutation_test.mean_diff",
             "core.stats.permutation_test.spearman",
             "core.stats.scan.corr.p", "core.stats.scan.spearman.p",
             "core.stats.fisher_exact", "core.stats.chi_square"}
ADJUSTING_OPS = {"core.stats.p_adjust.bonferroni", "core.stats.p_adjust.bh", "core.stats.confirm.bh"}
NODE_KEYS = {"id", "op", "version", "inputs", "outputs", "attributes", "capability"}


# Closed operation registry: input names and types are both part of the contract.
OPS = {
    "core.i32.add.checked": (("left", "right"), ("i32", "i32"), "i32"),
    "core.i32.sub.checked": (("left", "right"), ("i32", "i32"), "i32"),
    "core.i32.mul.checked": (("left", "right"), ("i32", "i32"), "i32"),
    "core.i32.div.checked": (("left", "right"), ("i32", "i32"), "i32"),
    "core.i32.rem.checked": (("left", "right"), ("i32", "i32"), "i32"),
    "core.i32.add.wrapping": (("left", "right"), ("i32", "i32"), "i32"),
    "core.i32.sub.wrapping": (("left", "right"), ("i32", "i32"), "i32"),
    "core.i32.mul.wrapping": (("left", "right"), ("i32", "i32"), "i32"),
    "core.i32.eq": (("left", "right"), ("i32", "i32"), "bool"),
    "core.i32.ne": (("left", "right"), ("i32", "i32"), "bool"),
    "core.i32.lt": (("left", "right"), ("i32", "i32"), "bool"),
    "core.i32.le": (("left", "right"), ("i32", "i32"), "bool"),
    "core.i32.gt": (("left", "right"), ("i32", "i32"), "bool"),
    "core.i32.ge": (("left", "right"), ("i32", "i32"), "bool"),
    "core.bool.and": (("left", "right"), ("bool", "bool"), "bool"),
    "core.bool.or": (("left", "right"), ("bool", "bool"), "bool"),
    "core.bool.not": (("value",), ("bool",), "bool"),
    "core.bool.select": (("condition", "if_true", "if_false"), ("bool", "same", "same"), "same"),
    "core.i32.trace": (("value",), ("i32",), "i32"),
    "core.clock.now_ms": ((), (), "u64"),
    "core.random.u64": ((), (), "u64"),
    "core.str.eq": (("left", "right"), ("str", "str"), "bool"),
    "core.str.normalize_arabic.arabic_1": (("value",), ("str",), "str"),
    "core.text.token.frequency": (("text", "tokenizer", "normalization"), ("str", "str", "str"), "str"),
    "core.text.ngram.frequency": (("text", "n", "tokenizer", "normalization"), ("str", "i32", "str", "str"), "str"),
}
OPS.update(numeric.NUM_OPS)
OPS.update(int64.I64_OPS)
OPS.update(uint64.U64_OPS)
OPS.update(bytes_mod.BYTES_OPS)
OPS.update(strings_mod.STR_OPS)
OPS.update(files_mod.FILE_OPS)
OPS.update(platform_ops.PLATFORM_OPS)
# Effect contract per operation: declared effects and the authority a capability must carry.
# Operations absent from this table are pure and accept no capability.
OP_EFFECTS = {
    "core.i32.trace": {"effects": ("trace.write",), "requires": "Trace.Write"},
    "core.clock.now_ms": {"effects": ("clock.read",), "requires": "Clock.Read"},
    "core.random.u64": {"effects": ("random.read",), "requires": "Random.Read"},
    "core.file.read.bytes": {"effects": ("file.read",), "requires": files_mod.FILE_READ_AUTHORITY},
}
OP_EFFECTS.update(platform_ops.PLATFORM_EFFECTS)
# Effects that read a value from the host: the granted capability's handler supplies it.
SOURCE_OPS = ("core.clock.now_ms", "core.random.u64")


def read_source(grant: Any, where: str) -> int:
    """Read one u64 from a source capability; no handler or a bad value fails closed."""
    value = grant.handler(None) if grant.handler is not None else None
    if type(value) is not int or not 0 <= value < 2**64:
        raise NovaError(f"{where}: the {grant.authority} provider did not return a u64.",
                        code=ErrorCode.INVALID_INPUT, category=ErrorCategory.VALIDATION)
    return value


INPUT_TYPES = {"i32", "i64", "u64", "bool", "f64", "f64[]", "str", "bytes"}
VALUE_TYPES = {"bool", "i32", "i64", "u64", "f64", "f64[]", "str", "bytes", "tensor"}
_AUTHORITY = re.compile(r"^[A-Z][A-Za-z0-9]*\.[A-Z][A-Za-z0-9]*$")
_CAP_NAME = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")


def wrap_i32(value: int) -> int:
    """Reduce an integer to i32 with two's-complement wrap-around."""
    return (value + 2**31) % 2**32 - 2**31


def i32_div(left: int, right: int, where: str) -> int:
    """Division truncating toward zero. Division by zero is an error; INT_MIN / -1 overflows
    (reported by the caller's range check)."""
    if right == 0:
        raise NovaError(
            f"{where}: division by zero.",
            code=ErrorCode.DIVIDE_BY_ZERO,
            category=ErrorCategory.EXECUTION,
            payload={"where": where, "op": "i32.div"},
        )
    quotient = abs(left) // abs(right)
    return -quotient if (left < 0) != (right < 0) else quotient


def i32_rem(left: int, right: int, where: str) -> int:
    """Remainder with the sign of the dividend, so that left == div * right + rem.
    Division by zero is an error; INT_MIN rem -1 is 0 (never overflows)."""
    if right == 0:
        raise NovaError(
            f"{where}: division by zero.",
            code=ErrorCode.DIVIDE_BY_ZERO,
            category=ErrorCategory.EXECUTION,
            payload={"where": where, "op": "i32.rem"},
        )
    return left - i32_div(left, right, where) * right


@dataclass
class Capability:
    """Runtime authority handle supplied by the execution environment.

    A module can only *request* a capability; it never creates or grants one.
    """
    authority: str
    handler: Callable[[Any], None] | None = None
    revoked: bool = False
    closed: bool = False
    scope: Any = None

    def __post_init__(self) -> None:
        if self.closed:  # a released handle grants nothing
            self.revoked = True

    def close(self) -> None:
        """Release any external resource owned by this capability handle.

        Deterministic and idempotent. If the handler exposes ``close()`` or
        ``release()``, it is called until it succeeds once. The capability is
        revoked first, so effect checks fail closed even when release fails;
        ``closed`` is set only after success, so a failed release can be retried.
        """
        if self.closed or getattr(self, "_releasing", False):
            return
        self.revoked = True
        handler = self.handler
        cleanup = getattr(handler, "close", None)
        if not callable(cleanup):
            cleanup = getattr(handler, "release", None)
        if callable(cleanup):
            self._releasing = True
            try:
                cleanup()
            finally:
                self._releasing = False
        self.closed = True

    def __enter__(self) -> "Capability":
        return self

    def __exit__(self, exc_type: Any, exc: Any, tb: Any) -> None:
        self.close()


def release_capabilities(capabilities: Mapping[str, Capability] | None) -> None:
    """Deterministically close capability-owned resources.

    Attempts every capability in sorted-name order and re-raises the first
    cleanup error after all close attempts have been made.
    """
    if not capabilities:
        return
    first_error: Exception | None = None
    for name in sorted(capabilities):
        cap = capabilities[name]
        if not isinstance(cap, Capability):
            continue
        try:
            cap.close()
        except Exception as exc:  # noqa: BLE001 - cleanup must attempt all handles
            if first_error is None:
                first_error = exc
    if first_error is not None:
        raise first_error
CONSTANT_TYPES = {"bool", "i32", "i64", "u32", "u64", "f32", "f64", "f64[]", "str", "bytes"}
INTEGER_RANGES = {
    "i32": (-(2**31), 2**31 - 1),
    "i64": (-(2**63), 2**63 - 1),
    "u32": (0, 2**32 - 1),
    "u64": (0, 2**64 - 1),
}

# Arabic normalization form "arabic_1" (versioned, deterministic, pure).
# The form name is part of the contract: future forms must use a new version name.
ARABIC_NORMALIZATION_FORM = "arabic_1"
_ARABIC_DIACRITICS = set(range(0x064B, 0x0660)) | {0x0670} | set(range(0x06D6, 0x06EE))
_ARABIC_NORMALIZE_MAP = str.maketrans({
    "\u0622": "\u0627",  # ALEF WITH MADDA ABOVE -> ALEF
    "\u0623": "\u0627",  # ALEF WITH HAMZA ABOVE -> ALEF
    "\u0625": "\u0627",  # ALEF WITH HAMZA BELOW -> ALEF
    "\u0671": "\u0627",  # ALEF WASLA -> ALEF
    "\u0629": "\u0647",  # TEH MARBUTA -> HEH
    "\u0649": "\u064A",  # ALEF MAKSURA -> YEH
    "\u0640": None,      # TATWEEL -> removed
})


def normalize_arabic(text: str, form: str = ARABIC_NORMALIZATION_FORM) -> str:
    """Normalize Arabic text using a named, versioned form.

    ``arabic-1`` (deterministic): removes tatweel and Arabic tashkeel/diacritics,
    and normalizes common Alef/Teh Marbuta/Alef Maksura variants to canonical forms.
    It does not perform locale-specific collation or semantic rewriting.
    """
    if form != ARABIC_NORMALIZATION_FORM:
        raise NovaError(f"Unsupported Arabic normalization form {form!r}; expected {ARABIC_NORMALIZATION_FORM!r}.")
    mapped = text.translate(_ARABIC_NORMALIZE_MAP)
    return "".join(ch for ch in mapped if ord(ch) not in _ARABIC_DIACRITICS)


MAX_MODULE_BYTES = 64 * 1024 * 1024


def load_module(source: str | Path | dict[str, Any]) -> dict[str, Any]:
    """Load a bounded NOVA module from a path, JSON string, or already-parsed dict."""
    if isinstance(source, dict):
        return source
    if isinstance(source, Path):
        try:
            with source.open("rb") as handle:
                raw_bytes = handle.read(MAX_MODULE_BYTES + 1)
        except ValueError as exc:
            raise NovaError(f"Invalid module path {str(source)!r}: {str(exc)[:120]}") from None
        except OSError:
            raise
        if len(raw_bytes) > MAX_MODULE_BYTES:
            raise NovaError(f"Module file exceeds {MAX_MODULE_BYTES} bytes.")
        try:
            raw = raw_bytes.decode("utf-8")
        except UnicodeDecodeError as exc:
            raise NovaError(f"Module file is not valid UTF-8: {str(exc)[:120]}") from None
        if source.suffix == ".nova":
            from .text import parse_text  # local import: text.py imports NovaError from here
            return parse_text(raw)
    else:
        candidate = Path(source)
        try:
            if "\n" not in source and not source.lstrip().startswith("{") and candidate.exists():
                return load_module(candidate)
        except (OSError, ValueError):
            # Invalid or oversized path candidates must not block JSON parsing.
            # Path.exists() can raise ValueError for strings containing NUL bytes.
            pass
        raw = source
        # Cheap guard before encoding: UTF-8 byte length is >= codepoint count.
        if len(raw) > MAX_MODULE_BYTES:
            raise NovaError(f"Inline NOVA module exceeds {MAX_MODULE_BYTES} bytes.")
        try:
            raw_size = len(raw.encode("utf-8"))
        except UnicodeEncodeError:
            raise NovaError("Inline NOVA module is not valid UTF-8 text.") from None
        if raw_size > MAX_MODULE_BYTES:
            raise NovaError(f"Inline NOVA module exceeds {MAX_MODULE_BYTES} bytes.")
    def _reject_nonfinite_float(token: str) -> float:
        value = float(token)
        if not math.isfinite(value):
            raise ValueError("non-finite JSON number is not allowed")
        return value

    try:
        preflight_json_tokens(raw, "NOVA module")
        data = json.loads(
            raw,
            object_pairs_hook=_unique_json_object,
            parse_constant=lambda token: (_ for _ in ()).throw(ValueError(f"invalid JSON constant {token!r}")),
            parse_float=_reject_nonfinite_float,
        )
    except (ValueError, TypeError, RecursionError) as exc:  # includes JSONDecodeError and int-digit limit
        raise NovaError(f"Invalid NOVA JSON: {str(exc)[:200]}") from exc
    if not isinstance(data, dict):
        raise NovaError("A NOVA module must be a JSON object.")
    return data


def _require(
    condition: bool,
    message: str,
    *,
    code: str = ErrorCode.VALIDATION_ERROR,
    category: str = ErrorCategory.VALIDATION,
    payload: dict[str, Any] | None = None,
) -> None:
    if not condition:
        raise NovaError(message, code=code, category=category, payload=payload)


def _fail(
    message: str,
    *,
    code: str,
    category: str,
    payload: dict[str, Any] | None = None,
) -> None:
    raise NovaError(message, code=code, category=category, payload=payload)


def _split_ref(ref: Any, node_id: str) -> tuple[str, str]:
    _require(isinstance(ref, str) and "." in ref,
             f"Node {node_id}: input references must use node_id.output_name.")
    producer, output = ref.split(".", 1)
    _require(bool(producer) and bool(output) and "." not in output,
             f"Node {node_id}: invalid value reference {ref!r}.")
    return producer, output


REFINEMENT_BASES = ("i32", "i64", "u64")


def refinement_of(node: dict[str, Any], where: str) -> "refinement.RefinementType | None":
    """The refinement a ``core.input``/``core.const`` node declares, validated, or ``None``.

    The attribute is ``{"refinement": {"name": "Month", "min": 1, "max": 12}}`` and applies only to
    i32, i64 and u64 nodes; the node's value stays a plain integer of that base type.
    """
    attrs = node.get("attributes", {})
    if not isinstance(attrs, dict) or "refinement" not in attrs:
        return None
    declared = attrs["refinement"]
    value_type = node["outputs"]["value"]
    _require(value_type in REFINEMENT_BASES,
             f"{where}: a refinement needs an i32, i64 or u64 base type, not {value_type!r}.")
    _require(isinstance(declared, dict) and set(declared) == {"name", "min", "max"},
             f"{where}: refinement must be an object with exactly name, min and max.")
    try:
        return refinement.RefinementType(declared["name"], value_type, declared["min"], declared["max"])
    except ValueError as exc:
        raise NovaError(f"{where}: invalid refinement: {exc}.") from None


def _constant(value: Any, value_type: str, where: str, limits: Limits | None = None) -> None:
    if value_type == "f64[]":
        _require(isinstance(value, list), f"{where}: expected an array constant.")
        numeric.to_array(value, where, (limits or DEFAULT_LIMITS).max_array_length)
    elif value_type == "bytes":
        _require(isinstance(value, list), f"{where}: expected a bytes constant (array of integers 0..255).")
        bytes_mod.to_bytes(value, where, (limits or DEFAULT_LIMITS).max_array_length)
    elif value_type == "f64":
        _require(type(value) in {int, float}, f"{where}: expected a finite numeric constant.")
        numeric.to_f64(value, where)
    elif value_type == "bool":
        _require(type(value) is bool, f"{where}: expected bool constant.")
    elif value_type == "str":
        _require(isinstance(value, str), f"{where}: expected a Unicode string constant.")
    elif value_type in INTEGER_RANGES:
        low, high = INTEGER_RANGES[value_type]
        _require(type(value) is int and low <= value <= high,
                 f"{where}: expected a value in {value_type} range [{low}, {high}].")
    else:
        finite = False
        if type(value) in {int, float}:
            try:
                finite = math.isfinite(value)
            except OverflowError:
                finite = False
        _require(finite, f"{where}: expected a finite numeric constant.")


def validate_module(module: dict[str, Any], limits: Limits | None = None) -> dict[str, list[str]]:
    """Validate structure, operation signatures, types, references, and cycles.

    Returns a graph-name to topological-node-order mapping.
    """
    _require(isinstance(module, dict), "A NOVA module must be an object.")
    _require(module.get("format") == "nova.graph/0.1",
             "Unsupported or missing format; expected nova.graph/0.1.")
    _require(set(module) <= MODULE_KEYS, "Module has an unknown field.")
    graphs = module.get("graphs")
    _require(isinstance(graphs, list) and graphs,
             "Module must contain a non-empty graphs array.")

    limits = limits or DEFAULT_LIMITS
    _require(len(graphs) <= limits.max_graphs,
             f"Module has {len(graphs)} graphs; the limit is {limits.max_graphs}.")
    graphs_by_name = {
        g["name"]: g for g in graphs
        if isinstance(g, dict) and isinstance(g.get("name"), str)
    }
    orders: dict[str, list[str]] = {}
    graph_names: set[str] = set()
    total_nodes = 0

    for graph in graphs:
        _require(isinstance(graph, dict), "Each graph must be an object.")
        _require(set(graph) <= GRAPH_KEYS, "A graph has an unknown field.")
        name = graph.get("name")
        _require(isinstance(name, str) and name.strip(), "Each graph needs a non-empty name.")
        _require(len(name) <= limits.max_identifier_length,
                 f"Graph name exceeds {limits.max_identifier_length} characters.")
        _require(name not in graph_names, f"Duplicate graph name: {name}.")
        graph_names.add(name)

        declared_caps = graph.get("capabilities", {})
        _require(isinstance(declared_caps, dict), f"Graph {name}: capabilities must be an object.")
        _require(len(declared_caps) <= limits.max_capabilities_per_graph,
                 f"Graph {name}: {len(declared_caps)} capabilities exceed the limit of "
                 f"{limits.max_capabilities_per_graph}.")
        for cap_name, authority in declared_caps.items():
            _require(isinstance(cap_name, str) and bool(_CAP_NAME.match(cap_name)),
                     f"Graph {name}: invalid capability name {cap_name!r}.")
            _require(isinstance(authority, str) and bool(_AUTHORITY.match(authority)),
                     f"Graph {name}: capability {cap_name} needs an authority like Domain.Access.")

        nodes = graph.get("nodes")
        _require(isinstance(nodes, list), f"Graph {name}: nodes must be an array.")
        total_nodes += len(nodes)
        _require(len(nodes) <= limits.max_nodes_per_graph,
                 f"Graph {name}: {len(nodes)} nodes exceed the limit of {limits.max_nodes_per_graph}.")
        _require(total_nodes <= limits.max_total_nodes,
                 f"Module has more than {limits.max_total_nodes} nodes in total.")
        by_id: dict[str, dict[str, Any]] = {}
        for node in nodes:
            _require(isinstance(node, dict), f"Graph {name}: each node must be an object.")
            _require(set(node) <= NODE_KEYS, f"Graph {name}: a node has an unknown field.")
            node_id = node.get("id")
            _require(isinstance(node_id, str) and node_id.strip(),
                     f"Graph {name}: every node needs a non-empty id.")
            _require(len(node_id) <= limits.max_identifier_length,
                     f"Graph {name}: a node id exceeds {limits.max_identifier_length} characters.")
            _require(node_id not in by_id, f"Graph {name}: duplicate node id {node_id}.")
            by_id[node_id] = node

        output_types: dict[tuple[str, str], str] = {}
        dependencies: dict[str, set[str]] = {node_id: set() for node_id in by_id}

        for node_id, node in by_id.items():
            op = node.get("op")
            _require(isinstance(op, str) and (op in {"core.const", "core.input", loops.LOOP_OP, regions.IF_OP} or op in OPS),
                     f"Graph {name}, node {node_id}: unknown operation {op!r}.")
            _require(type(node.get("version")) is int and node["version"] == 1,
                     f"Graph {name}, node {node_id}: unsupported operation version.")
            inputs = node.get("inputs", {})
            outputs = node.get("outputs")
            attrs = node.get("attributes", {})
            _require(isinstance(inputs, dict), f"Node {node_id}: inputs must be an object.")
            _require(isinstance(outputs, dict), f"Node {node_id}: outputs must be an object.")
            _require(isinstance(attrs, dict), f"Node {node_id}: attributes must be an object.")

            required = OP_EFFECTS.get(op, {}).get("requires")
            if required:
                cap_ref = node.get("capability")
                _require(isinstance(cap_ref, str) and cap_ref in declared_caps,
                         f"Node {node_id}: {op} requires a declared capability ({required}).")
                _require(declared_caps[cap_ref] == required,
                         f"Node {node_id}: capability {cap_ref} has authority {declared_caps[cap_ref]}, "
                         f"but {op} requires {required}.")
            else:
                _require("capability" not in node,
                         f"Node {node_id}: {op} is pure and does not accept a capability.")

            if op == "core.input":
                _require(not inputs and set(attrs) <= {"refinement"},
                         f"Node {node_id}: input takes no inputs and only an optional refinement attribute.")
                refinement_of(node, f"Node {node_id}")
                _require(set(outputs) == {"value"}, f"Node {node_id}: input outputs value only.")
                _require(isinstance(outputs["value"], str) and outputs["value"] in INPUT_TYPES,
                         f"Node {node_id}: unsupported input type {outputs['value']!r}.")
                output_types[(node_id, "value")] = outputs["value"]
                continue

            if op == "core.const":
                _require(not inputs, f"Node {node_id}: const takes no inputs.")
                _require(set(outputs) == {"value"}, f"Node {node_id}: const outputs value only.")
                _require("value" in attrs and set(attrs) <= {"value", "refinement"},
                         f"Node {node_id}: const requires a value attribute and allows only a refinement besides it.")
                value_type = outputs["value"]
                _require(isinstance(value_type, str) and value_type in CONSTANT_TYPES,
                         f"Node {node_id}: unsupported constant type {value_type!r}.")
                _constant(attrs["value"], value_type, f"Node {node_id}", limits)
                declared_refinement = refinement_of(node, f"Node {node_id}")
                if declared_refinement is not None:
                    try:
                        refinement.check_value(declared_refinement, attrs["value"], where=f"Node {node_id}")
                    except NovaError as exc:
                        raise NovaError(str(exc)) from None
                output_types[(node_id, "value")] = value_type
                continue

            if op == regions.IF_OP:
                regions.check_attributes(node_id, attrs)
                _require("condition" in inputs,
                         f"Node {node_id}: {regions.IF_OP} requires an input named condition.")
                _require(isinstance(outputs, dict) and set(outputs) == {"value"}
                         and isinstance(outputs["value"], str) and outputs["value"] in regions.STATE_TYPES,
                         f"Node {node_id}: a conditional declares one scalar output named value.")
                for ref in inputs.values():
                    producer, _ = _split_ref(ref, node_id)
                    _require(producer in by_id, f"Node {node_id}: missing producer node {producer}.")
                    dependencies[node_id].add(producer)
                output_types[(node_id, "value")] = outputs["value"]
                continue
            if op == loops.LOOP_OP:
                loops.check_attributes(node_id, attrs)
                _require(isinstance(inputs, dict) and inputs, f"Node {node_id}: a loop needs state inputs.")
                _require(isinstance(outputs, dict) and set(outputs) == {"value"}
                         and isinstance(outputs["value"], str) and outputs["value"] in VALUE_TYPES,
                         f"Node {node_id}: a loop declares one supported scalar output named value.")
                for ref in inputs.values():
                    producer, _ = _split_ref(ref, node_id)
                    _require(producer in by_id, f"Node {node_id}: missing producer node {producer}.")
                    dependencies[node_id].add(producer)
                output_types[(node_id, "value")] = outputs["value"]
                continue
            input_names, _, output_type = OPS[op]
            _require(set(inputs) == set(input_names),
                     f"Node {node_id}: {op} inputs must be exactly {input_names}.")
            _require(set(outputs) == {"value"},
                     f"Node {node_id}: {op} must declare one output named value.")
            _require(not attrs, f"Node {node_id}: {op} does not accept attributes.")
            _require(isinstance(outputs["value"], str) and outputs["value"] in VALUE_TYPES,
                     f"Node {node_id}: unsupported output type.")
            for ref in inputs.values():
                producer, _ = _split_ref(ref, node_id)
                _require(producer in by_id,
                         f"Node {node_id}: missing producer node {producer}.")
                dependencies[node_id].add(producer)
            output_types[(node_id, "value")] = outputs["value"]

        for node_id, node in by_id.items():
            op = node["op"]
            if op in {"core.const", "core.input"}:
                continue
            if op == regions.IF_OP:
                input_types = {}
                for key, ref in node["inputs"].items():
                    producer, output_name = _split_ref(ref, node_id)
                    _require((producer, output_name) in output_types,
                             f"Node {node_id}: producer {producer} has no output {output_name}.")
                    input_types[key] = output_types[(producer, output_name)]
                regions.validate(node, input_types, graphs_by_name)
                continue
            if op == loops.LOOP_OP:
                state_types = {}
                for key, ref in node["inputs"].items():
                    producer, output_name = _split_ref(ref, node_id)
                    _require((producer, output_name) in output_types,
                             f"Node {node_id}: producer {producer} has no output {output_name}.")
                    state_types[key] = output_types[(producer, output_name)]
                loops.validate(node, state_types, graphs_by_name)
                continue
            input_names, expected_types, output_type = OPS[op]
            input_types = []
            for input_name in input_names:
                producer, output_name = _split_ref(node["inputs"][input_name], node_id)
                _require((producer, output_name) in output_types,
                         f"Node {node_id}: producer {producer} has no output {output_name}.")
                input_types.append(output_types[(producer, output_name)])
            if op == "core.bool.select":
                _require(input_types[0] == "bool" and input_types[1] == input_types[2],
                         f"Node {node_id}: select expects bool, T, T.")
                _require(node["outputs"]["value"] == input_types[1],
                         f"Node {node_id}: select output type must match selected values.")
            else:
                _require(tuple(input_types) == expected_types,
                         f"Node {node_id}: {op} expects inputs {expected_types}, got {tuple(input_types)}.")
                _require(node["outputs"]["value"] == output_type,
                         f"Node {node_id}: incorrect output type for {op}.")

        # Preconditions first: a node that a ``requires`` entry depends on (or the entry itself) is scheduled
        # before every unrelated node, so a failed precondition stops the run before later failures occur.
        declared_requires = graph.get("requires")
        required_roots = [ref_id for ref_id in (declared_requires if isinstance(declared_requires, list) else [])
                          if isinstance(ref_id, str) and ref_id in by_id]
        urgent: set[str] = set()
        stack = list(required_roots)
        while stack:
            current = stack.pop()
            if current not in urgent:
                urgent.add(current)
                stack.extend(dependencies[current])
        priority = lambda key: (0 if key in urgent else 1, key)  # noqa: E731

        # Kahn's algorithm: O(V + E log V), urgent nodes first, then smallest node id (deterministic).
        remaining = {key: len(value) for key, value in dependencies.items()}
        dependents: dict[str, list[str]] = {key: [] for key in dependencies}
        for consumer, producers in dependencies.items():
            for producer in producers:
                dependents[producer].append(consumer)
        order: list[str] = []
        ready = [priority(key) for key, count in remaining.items() if count == 0]
        heapq.heapify(ready)
        while ready:
            current = heapq.heappop(ready)[1]
            order.append(current)
            for consumer in dependents[current]:
                remaining[consumer] -= 1
                if remaining[consumer] == 0:
                    heapq.heappush(ready, priority(consumer))
        _require(len(order) == len(by_id),
                 f"Graph {name}: dependency cycle detected.")

        # Conflicting effects must be ordered by an explicit dependency chain.
        # Keep only the latest ancestor position for each effect kind, not a full
        # transitive-ancestor bitset for every node (which is quadratic on long chains).
        position = {node_id: i for i, node_id in enumerate(order)}
        effect_kinds = {
            effect
            for node_id in order
            for effect in OP_EFFECTS.get(by_id[node_id]["op"], {}).get("effects", ())
        }
        latest_effect_at: dict[str, list[int]] = {
            effect: [-1] * len(order) for effect in effect_kinds
        }
        last_by_effect: dict[str, str] = {}
        for index, node_id in enumerate(order):
            latest_ancestors = {effect: -1 for effect in effect_kinds}
            for dep in dependencies[node_id]:
                dep_index = position[dep]
                for effect in effect_kinds:
                    candidate = latest_effect_at[effect][dep_index]
                    if candidate > latest_ancestors[effect]:
                        latest_ancestors[effect] = candidate
            current_effects = OP_EFFECTS.get(by_id[node_id]["op"], {}).get("effects", ())
            for effect in current_effects:
                previous = last_by_effect.get(effect)
                if previous is not None:
                    _require(latest_ancestors[effect] == position[previous],
                             f"Graph {name}: nodes {previous} and {node_id} both perform {effect} "
                             f"without an explicit ordering dependency.")
                last_by_effect[effect] = node_id
            for effect in effect_kinds:
                latest_effect_at[effect][index] = (
                    index if effect in current_effects else latest_ancestors[effect]
                )

        graph_outputs = graph.get("outputs", {})
        _require(isinstance(graph_outputs, dict), f"Graph {name}: outputs must be an object.")
        for output_name, ref in graph_outputs.items():
            _require(isinstance(output_name, str) and output_name.strip(),
                     f"Graph {name}: output names must be non-empty strings.")
            producer, value_name = _split_ref(ref, f"graph output {output_name}")
            _require((producer, value_name) in output_types,
                     f"Graph {name}: invalid graph output reference {ref!r}.")
            _require(output_types[(producer, value_name)] != "tensor",
                     f"Graph {name}: a tensor cannot be a graph output; use flatten or shape.")

        for kind in ("requires", "ensures"):
            declared = graph.get(kind, [])
            _require(isinstance(declared, list) and len(declared) <= limits.max_nodes_per_graph,
                     f"Graph {name}: {kind} must be an array of node ids.")
            _require(len(set(map(str, declared))) == len(declared),
                     f"Graph {name}: duplicate entry in {kind}.")
            for ref_id in declared:
                _require(isinstance(ref_id, str) and ref_id in by_id,
                         f"Graph {name}: {kind} refers to unknown node {str(ref_id)[:40]!r}.")
                _require(output_types[(ref_id, "value")] == "bool",
                         f"Graph {name}: {kind} entry {ref_id} must be a bool node.")
        if "adjusted_only" in graph:
            _require(graph["adjusted_only"] is True,
                     f"Graph {name}: adjusted_only must be true when present.")
        orders[name] = order

    # Conditional branches form a DAG. Validate that graph before recursively
    # propagating adjusted-only taint through each selected region's result.
    regions.validate_graph_nesting(graphs_by_name)

    taint_cache: dict[str, set[str]] = {}

    def tainted_nodes(graph_name: str) -> set[str]:
        cached = taint_cache.get(graph_name)
        if cached is not None:
            return cached
        current_graph = graphs_by_name[graph_name]
        current_nodes = {node["id"]: node for node in current_graph["nodes"]}
        tainted: set[str] = set()
        for current_id in orders[graph_name]:
            current_node = current_nodes[current_id]
            current_op = current_node["op"]
            if current_op in RAW_P_OPS:
                tainted.add(current_id)
                continue
            if current_op in ADJUSTING_OPS:
                continue
            if current_op == regions.IF_OP:
                attrs = current_node["attributes"]
                branch_is_tainted = False
                for branch_key in ("then", "else"):
                    branch_name = attrs[branch_key]
                    branch = graphs_by_name[branch_name]
                    branch_producer = _split_ref(
                        branch["outputs"]["value"], f"Graph {branch_name} output value"
                    )[0]
                    if branch_producer in tainted_nodes(branch_name):
                        branch_is_tainted = True
                        break
                if branch_is_tainted or any(
                    _split_ref(ref, current_id)[0] in tainted
                    for ref in current_node.get("inputs", {}).values()
                ):
                    tainted.add(current_id)
                continue
            if any(_split_ref(ref, current_id)[0] in tainted
                   for ref in current_node.get("inputs", {}).values()):
                tainted.add(current_id)
        taint_cache[graph_name] = tainted
        return tainted

    for graph_name, current_graph in graphs_by_name.items():
        if current_graph.get("adjusted_only") is True:
            current_taint = tainted_nodes(graph_name)
            for output_name, ref in current_graph.get("outputs", {}).items():
                _require(_split_ref(ref, f"graph output {output_name}")[0] not in current_taint,
                         f"Graph {graph_name}: adjusted_only: output {output_name} carries an unadjusted p-value.")
    _check_refinement_identity(module)
    return orders


def _check_refinement_identity(module: dict[str, Any]) -> None:
    """A refinement name denotes one type per module: the same base and bounds everywhere."""
    seen: dict[str, "refinement.RefinementType"] = {}
    for graph in module["graphs"]:
        for node in graph["nodes"]:
            if node["op"] not in ("core.input", "core.const"):
                continue
            declared = refinement_of(node, f"Node {node['id']}")
            if declared is None:
                continue
            first = seen.setdefault(declared.name, declared)
            _require(first == declared,
                     f"Graph {graph['name']}, node {node['id']}: refinement {declared.name} is "
                     f"{declared.base_type} in [{declared.minimum}, {declared.maximum}] here but "
                     f"{first.base_type} in [{first.minimum}, {first.maximum}] elsewhere in the module.")


def has_refinements(module: dict[str, Any]) -> bool:
    """True if any graph node declares a refinement (executors without support must reject these)."""
    return any(isinstance(node.get("attributes"), dict) and "refinement" in node["attributes"]
               for graph in module.get("graphs", []) for node in graph.get("nodes", []))


def check_input_value(value: Any, value_type: str, where: str, limits: Limits | None = None) -> Any:
    """Validate an input and return its normalized form (f64 -> float, f64[]/bytes -> tuple)."""
    if value_type in ("f64", "f64[]"):
        return numeric.normalize(value, value_type, where, (limits or DEFAULT_LIMITS).max_array_length)
    if value_type == "bytes":
        return bytes_mod.to_bytes(value, where, (limits or DEFAULT_LIMITS).max_array_length)
    if value_type == "bool":
        ok = type(value) is bool
    elif value_type == "str":
        ok = isinstance(value, str)
    else:
        low, high = INTEGER_RANGES[value_type]
        ok = type(value) is int and low <= value <= high
    _require(ok, f"{where}: input must be {value_type}, got {repr(value)[:40]}.")
    return value


def bind_inputs(graph: dict[str, Any], provided: Mapping[str, Any] | None,
                limits: Limits | None = None) -> dict[str, Any]:
    """Match caller-supplied inputs to the graph's ``core.input`` nodes. Missing, unknown, and
    wrongly typed inputs fail closed. Returns node id -> value."""
    declared = {node["id"]: node["outputs"]["value"] for node in graph["nodes"] if node["op"] == "core.input"}
    refinements = {node["id"]: refinement_of(node, f"Node {node['id']}")
                   for node in graph["nodes"] if node["op"] == "core.input"}
    provided = {} if provided is None else provided
    _require(isinstance(provided, Mapping), "Inputs must be an object mapping names to values.")
    for name in provided:
        _require(name in declared, f"Graph {graph['name']}: unknown input {name!r}.")
    bound = {}
    for name, value_type in declared.items():
        _require(name in provided, f"Node {name}: missing input value.")
        bound[name] = check_input_value(provided[name], value_type, f"Node {name}", limits)
        if refinements[name] is not None:
            refinement.check_value(refinements[name], bound[name], where=f"Node {name}")
    return bound


@dataclass(frozen=True)
class Budget:
    """Execution budget of one run; separate from validation ``Limits``.

    ``max_steps`` bounds every executed graph node across the run, including nodes in
    selected nested conditional regions and loop bodies. ``max_work`` bounds estimated
    work units across the same run: 1 per node, plus the elements of every array argument,
    plus permutations (or resamples) x sample size for resampling operations. ``None``
    means unbounded. Exceeding a budget aborts the run with ``NovaError`` (fail closed);
    it is never reported as a result. ``max_cells`` bounds the memory held by node results:
    one cell per scalar and one per array element, summed over all results of the run (the
    interpreter keeps every result until the run ends, so the sum is the peak). Each loop
    body iteration is limited by the remaining cells and body results do not accumulate
    across iterations.
    """
    max_steps: int | None = None
    max_work: int | None = None
    max_cells: int | None = None


@dataclass
class _ExecutionBudgetState:
    """Mutable execution counters shared by recursively executed graphs in one run."""
    steps: int = 0
    work: int = 0
    region_work: int = 0
    effects: list[tuple[str, str]] = field(default_factory=list)


def _end_failed_run(error: BaseException, state: _ExecutionBudgetState) -> None:
    """Release the values a failed run still holds and report the effects it had performed."""
    traceback.clear_frames(error.__traceback__)
    error.effects_performed = tuple(state.effects)  # type: ignore[attr-defined]


def _charge_region_work(
    node_id: str,
    branch_name: str,
    node_count: int,
    state: _ExecutionBudgetState,
    limits: Limits,
) -> None:
    """Charge selected conditional-region nodes cumulatively across one complete run."""
    projected = state.region_work + node_count
    _require(
        projected <= limits.max_region_work,
        f"Node {node_id}: conditional-region work {projected} exceeds the limit of {limits.max_region_work}.",
        code=ErrorCode.WORK_BUDGET_EXCEEDED,
        category=ErrorCategory.RESOURCE,
        payload={
            "where": f"Node {node_id}",
            "limit": limits.max_region_work,
            "kind": "region_work",
            "graph": branch_name,
        },
    )
    state.region_work = projected


_RESAMPLING = {"core.stats.permutation_test.spearman": 2, "core.stats.permutation_test.corr": 2, "core.stats.permutation_test.mean_diff": 2,
               "core.stats.bootstrap_ci.mean": 1, "core.stats.bootstrap_ci.median": 1,
               "core.stats.bootstrap_ci.corr": 2, "core.stats.bootstrap_ci.mean_diff": 2,
               "core.stats.scan.corr.p": 3, "core.stats.scan.spearman.p": 3}


def _work_units(op: str, args: list[Any]) -> int:
    work = 1 + sum(len(a) for a in args if isinstance(a, (list, tuple)))
    if op.startswith("core.stream.") and 1 <= args[1] <= len(args[0]) and args[2] >= 1:
        work += ((len(args[0]) - args[1]) // args[2] + 1) * args[1]
    index = _RESAMPLING.get(op)
    if index is not None and isinstance(args[index], int) and not isinstance(args[index], bool):
        columns = args[2] if op.startswith("core.stats.scan.") else 1
        if op in {"core.stats.permutation_test.mean_diff", "core.stats.bootstrap_ci.mean_diff"}:
            sample_size = len(args[0]) + len(args[1])
        else:
            sample_size = len(args[0])
        work += max(args[index], 0) * max(sample_size, 1) * max(columns, 1)
    return work


def default_graph_name(names: Sequence[str]) -> str:
    """Graph run when none is named: ``main`` if the module has one, else the first graph."""
    return "main" if "main" in names else next(iter(names))




def _estimated_result_bytes(value: Any) -> int:
    """Conservative retained-result estimate for the host sandbox memory meter."""
    if isinstance(value, (bytes, bytearray)):
        return max(1, len(value))
    if isinstance(value, str):
        # Conservative: UTF-8 can be up to 4 bytes per code point.
        return max(1, len(value.encode("utf-8", errors="surrogatepass")))
    if isinstance(value, (tuple, list)):
        return 64 + sum(8 + _estimated_result_bytes(item) for item in value)
    return 16


def execute_module(module: dict[str, Any], graph_name: str | None = None,
                   capabilities: Mapping[str, Capability] | None = None,
                   inputs: Mapping[str, Any] | None = None,
                   limits: Limits | None = None,
                   node_trace: list[tuple[str, str, Any]] | None = None,
                   budget: Budget | None = None,
                   _orders: dict[str, list[str]] | None = None,
                   _budget_state: _ExecutionBudgetState | None = None,
                   cancelled: Callable[[], bool] | None = None,
                   auto_release_capabilities: bool = False,
                   budget_meter: BudgetMeter | None = None) -> dict[str, Any]:
    """Validate and execute a graph using the small reference interpreter.

    ``capabilities`` maps names to handles the environment chooses to grant. Every
    capability the graph declares must be granted with the same authority, and is
    re-checked at each effect; anything missing or revoked fails closed.

    If ``node_trace`` is a list, each executed node appends ``(node_id, op, value)`` in
    execution order (a debugging aid for the reference interpreter; effects are unchanged).
    ``cancelled`` is an optional host cancellation check (C9 safe point): when it
    returns True, execution fails closed with ``nova.cancellation.cancelled``.
    When ``auto_release_capabilities`` is true, granted capabilities are released in
    deterministic order on both success and failure (original execution errors win).
    """
    state = _budget_state if _budget_state is not None else _ExecutionBudgetState()

    def run() -> dict[str, Any]:
        if budget_meter is not None:
            budget_meter.enter_recursion()
        try:
            try:
                return _execute_module_impl(
                    module, graph_name, capabilities, inputs, limits, node_trace,
                    budget, _orders, state, cancelled, budget_meter,
                )
            except BaseException as error:
                _end_failed_run(error, state)
                raise
        finally:
            if budget_meter is not None:
                budget_meter.exit_recursion()

    if not auto_release_capabilities:
        return run()
    grants = dict(capabilities or {})
    _exec_error: BaseException | None = None
    _exec_result: dict[str, Any] | None = None
    try:
        _exec_result = run()
    except BaseException as _e:
        _exec_error = _e
    try:
        release_capabilities(grants)
    except Exception:
        if _exec_error is None:
            raise
    if _exec_error is not None:
        raise _exec_error
    return _exec_result


def _execute_module_impl(module: dict[str, Any], graph_name: str | None = None,
                   capabilities: Mapping[str, Capability] | None = None,
                   inputs: Mapping[str, Any] | None = None,
                   limits: Limits | None = None,
                   node_trace: list[tuple[str, str, Any]] | None = None,
                   budget: Budget | None = None,
                   _orders: dict[str, list[str]] | None = None,
                   _budget_state: _ExecutionBudgetState | None = None,
                   cancelled: Callable[[], bool] | None = None,
                   budget_meter: BudgetMeter | None = None) -> dict[str, Any]:
    """Internal execute_module implementation (no auto-release wrapper)."""
    orders = _orders or validate_module(module, limits)
    graphs = {graph["name"]: graph for graph in module["graphs"]}
    selected = default_graph_name(list(graphs)) if graph_name is None else graph_name
    _require(selected in graphs, f"Unknown graph {selected!r}.")
    graph = graphs[selected]
    nodes = {node["id"]: node for node in graph["nodes"]}
    graph_types = {node["id"]: node["outputs"]["value"] for node in graph["nodes"]}
    values: dict[tuple[str, str], Any] = {}
    grants = dict(capabilities or {})
    limits = limits or DEFAULT_LIMITS
    bound = bind_inputs(graph, inputs, limits)

    def checked_grant(cap_name: str, authority: str, where: str) -> Capability:
        grant = grants.get(cap_name)
        _require(
            isinstance(grant, Capability),
            f"{where}: capability {cap_name} was not granted.",
            code=ErrorCode.CAPABILITY_MISSING,
            category=ErrorCategory.CAPABILITY,
            payload={"where": where, "capability": cap_name, "authority": authority},
        )
        _require(
            not grant.revoked,
            f"{where}: capability {cap_name} was revoked.",
            code=ErrorCode.CAPABILITY_REVOKED,
            category=ErrorCategory.CAPABILITY,
            payload={"where": where, "capability": cap_name, "authority": authority},
        )
        _require(
            grant.authority == authority,
            f"{where}: capability {cap_name} carries {grant.authority}, expected {authority}.",
            code=ErrorCode.CAPABILITY_AUTHORITY,
            category=ErrorCategory.CAPABILITY,
            payload={"where": where, "capability": cap_name, "expected": authority, "actual": grant.authority},
        )
        return grant

    for cap_name, authority in graph.get("capabilities", {}).items():
        checked_grant(cap_name, authority, f"Graph {selected}")

    required_ids = set(graph.get("requires", []))
    budget_state = _budget_state if _budget_state is not None else _ExecutionBudgetState()
    cells = 0

    def check_cancel(where: str) -> None:
        if cancelled is not None and cancelled():
            _fail(
                f"{where}: execution cancelled.",
                code=ErrorCode.CANCELLED,
                category=ErrorCategory.CANCELLATION,
                payload={"where": where},
            )

    for node_id in orders[selected]:
        node = nodes[node_id]
        op = node["op"]
        attrs = node.get("attributes", {})
        check_cancel(f"Node {node_id}")
        if budget_meter is not None:
            budget_meter.charge_cpu()
            if op in files_mod.FILE_OPS or op.startswith("core.db."):
                budget_meter.charge_file()
            elif op.startswith("core.net."):
                budget_meter.charge_network()
            elif op.startswith(("core.device.", "core.audio.")):
                budget_meter.charge_device()
        budget_state.steps += 1
        if budget is not None:
            _require(
                budget.max_steps is None or budget_state.steps <= budget.max_steps,
                f"Node {node_id}: step budget of {budget.max_steps} exceeded.",
                code=ErrorCode.STEP_BUDGET_EXCEEDED,
                category=ErrorCategory.RESOURCE,
                payload={"where": f"Node {node_id}", "limit": budget.max_steps, "kind": "steps"},
            )
            if budget.max_work is not None:
                budget_state.work += 1  # Every executed node consumes one base work unit.
                _require(
                    budget_state.work <= budget.max_work,
                    f"Node {node_id}: work budget of {budget.max_work} exceeded.",
                    code=ErrorCode.WORK_BUDGET_EXCEEDED,
                    category=ErrorCategory.RESOURCE,
                    payload={"where": f"Node {node_id}", "limit": budget.max_work, "kind": "work"},
                )
        if op == "core.const":
            if graph_types[node_id] == "bytes":
                result = bytes_mod.to_bytes(attrs["value"], f"Node {node_id}", limits.max_array_length)
            else:
                result = numeric.normalize(attrs["value"], graph_types[node_id], f"Node {node_id}",
                                           limits.max_array_length)
        elif op == "core.input":
            result = bound[node_id]
        elif op == loops.LOOP_OP:
            body_nodes = len(graphs[attrs["body"]]["nodes"])

            def charge() -> None:
                # The body executor shares the run counters and charges every body node,
                # including any selected conditional-region nodes nested inside it. This
                # pre-check avoids starting an iteration when its direct nodes cannot fit.
                if budget is not None:
                    _require(
                        budget.max_steps is None or budget_state.steps + body_nodes <= budget.max_steps,
                        f"Node {node_id}: step budget of {budget.max_steps} exceeded.",
                        code=ErrorCode.STEP_BUDGET_EXCEEDED,
                        category=ErrorCategory.RESOURCE,
                        payload={"where": f"Node {node_id}", "limit": budget.max_steps, "kind": "steps"},
                    )
                    _require(
                        budget.max_work is None or budget_state.work + body_nodes <= budget.max_work,
                        f"Node {node_id}: work budget of {budget.max_work} exceeded.",
                        code=ErrorCode.WORK_BUDGET_EXCEEDED,
                        category=ErrorCategory.RESOURCE,
                        payload={"where": f"Node {node_id}", "limit": budget.max_work, "kind": "work"},
                    )

            state = {key: values[_split_ref(ref, node_id)] for key, ref in node["inputs"].items()}
            body_budget = budget
            if budget is not None and budget.max_cells is not None:
                body_budget = Budget(
                    max_steps=budget.max_steps,
                    max_work=budget.max_work,
                    max_cells=budget.max_cells - cells,
                )
            result = loops.run(
                attrs,
                state,
                lambda st: execute_module(
                    module, attrs["body"], None, st, limits, None, body_budget, orders, budget_state, cancelled,
                    budget_meter=budget_meter,
                ),
                charge,
                f"Node {node_id}",
                cancel_check=lambda: check_cancel(f"Node {node_id}"),
            )
        elif op == regions.IF_OP:
            condition = values[_split_ref(node["inputs"]["condition"], node_id)]
            branch_name = attrs["then"] if condition else attrs["else"]
            _charge_region_work(
                node_id, branch_name, len(graphs[branch_name]["nodes"]), budget_state, limits
            )
            branch_budget = budget
            if budget is not None and budget.max_cells is not None:
                branch_budget = Budget(
                    max_steps=budget.max_steps,
                    max_work=budget.max_work,
                    max_cells=budget.max_cells - cells,
                )
            branch_inputs = {
                key: values[_split_ref(ref, node_id)] for key, ref in node["inputs"].items() if key != "condition"
            }
            branch_result = execute_module(
                module, branch_name, grants, branch_inputs, limits, node_trace, branch_budget, orders, budget_state, cancelled,
                budget_meter=budget_meter,
            )
            result = branch_result["value"]
        else:
            args = [values[_split_ref(node["inputs"][key], node_id)]
                    for key in OPS[op][0]]
            if budget is not None and budget.max_work is not None:
                # The base unit was charged above; add only argument/resampling work here.
                budget_state.work += _work_units(op, args) - 1
                _require(
                    budget_state.work <= budget.max_work,
                    f"Node {node_id}: work budget of {budget.max_work} exceeded.",
                    code=ErrorCode.WORK_BUDGET_EXCEEDED,
                    category=ErrorCategory.RESOURCE,
                    payload={"where": f"Node {node_id}", "limit": budget.max_work, "kind": "work"},
                )
            if op == "core.i32.add.checked":
                result = args[0] + args[1]
            elif op == "core.i32.sub.checked":
                result = args[0] - args[1]
            elif op == "core.i32.mul.checked":
                result = args[0] * args[1]
            elif op == "core.i32.div.checked":
                result = i32_div(args[0], args[1], f"Node {node_id}")
            elif op == "core.i32.rem.checked":
                result = i32_rem(args[0], args[1], f"Node {node_id}")
            elif op == "core.i32.add.wrapping":
                result = wrap_i32(args[0] + args[1])
            elif op == "core.i32.sub.wrapping":
                result = wrap_i32(args[0] - args[1])
            elif op == "core.i32.mul.wrapping":
                result = wrap_i32(args[0] * args[1])
            elif op == "core.i32.eq":
                result = args[0] == args[1]
            elif op == "core.i32.ne":
                result = args[0] != args[1]
            elif op == "core.i32.lt":
                result = args[0] < args[1]
            elif op == "core.i32.le":
                result = args[0] <= args[1]
            elif op == "core.i32.gt":
                result = args[0] > args[1]
            elif op == "core.i32.ge":
                result = args[0] >= args[1]
            elif op == "core.bool.and":
                result = args[0] and args[1]
            elif op == "core.bool.or":
                result = args[0] or args[1]
            elif op == "core.bool.not":
                result = not args[0]
            elif op == "core.bool.select":
                result = args[1] if args[0] else args[2]
            elif op == "core.i32.trace":
                grant = checked_grant(node["capability"], OP_EFFECTS[op]["requires"], f"Node {node_id}")
                if grant.handler is not None:
                    grant.handler(args[0])
                budget_state.effects.append((node_id, op))
                result = args[0]
            elif op in SOURCE_OPS:
                grant = checked_grant(node["capability"], OP_EFFECTS[op]["requires"], f"Node {node_id}")
                result = read_source(grant, f"Node {node_id}")
                budget_state.effects.append((node_id, op))
            elif op == "core.file.read.bytes":
                grant = checked_grant(node["capability"], OP_EFFECTS[op]["requires"], f"Node {node_id}")
                result = files_mod.read_file_bytes(
                    grant.scope, args[0], args[1], f"Node {node_id}", max_array_length=limits.max_array_length
                )
                budget_state.effects.append((node_id, op))
            elif op in platform_ops.PLATFORM_OPS:
                grant = checked_grant(node["capability"], OP_EFFECTS[op]["requires"], f"Node {node_id}")
                result = platform_ops.evaluate(
                    op, args, grant, f"Node {node_id}", limits.max_array_length
                )
                budget_state.effects.append((node_id, op))
            elif op == "core.str.eq":
                result = args[0] == args[1]
            elif op == "core.str.normalize_arabic.arabic_1":
                result = normalize_arabic(args[0], ARABIC_NORMALIZATION_FORM)
            elif op in strings_mod.STR_OPS:
                result = strings_mod.evaluate(op, args, f"Node {node_id}", limits.max_array_length)
            elif op in ngram.TEXT_FREQUENCY_OPS:
                result = ngram.evaluate(
                    op, args, f"Node {node_id}",
                    max_array_length=limits.max_array_length,
                    normalize_arabic=normalize_arabic,
                )
            elif op in bytes_mod.BYTES_OPS:
                result = bytes_mod.evaluate(op, args, f"Node {node_id}", limits.max_array_length)
            elif op in int64.I64_OPS:
                result = int64.evaluate(op, args, f"Node {node_id}")
            elif op in uint64.U64_OPS:
                result = uint64.evaluate(op, args, f"Node {node_id}")
            elif op in numeric.NUM_OPS:
                result = numeric.evaluate(op, args, f"Node {node_id}", limits)
            else:
                _fail(
                    f"Unsupported operation {op!r}.",
                    code=ErrorCode.UNSUPPORTED_OPERATION,
                    category=ErrorCategory.UNSUPPORTED,
                    payload={"where": f"Node {node_id}", "op": op},
                )
            if op in {"core.i32.add.checked", "core.i32.sub.checked", "core.i32.mul.checked", "core.i32.div.checked"}:
                _require(
                    I32_MIN <= result <= I32_MAX,
                    f"Node {node_id}: checked arithmetic overflow.",
                    code=ErrorCode.OVERFLOW,
                    category=ErrorCategory.EXECUTION,
                    payload={"where": f"Node {node_id}", "op": op},
                )

        if budget_meter is not None:
            budget_meter.charge_memory(_estimated_result_bytes(result))
        values[(node_id, "value")] = result
        if budget is not None and budget.max_cells is not None:
            cells += len(result) if isinstance(result, (list, tuple)) else 1
            _require(
                cells <= budget.max_cells,
                f"Node {node_id}: memory budget of {budget.max_cells} cells exceeded.",
                code=ErrorCode.CELL_BUDGET_EXCEEDED,
                category=ErrorCategory.RESOURCE,
                payload={"where": f"Node {node_id}", "limit": budget.max_cells, "kind": "cells"},
            )
        if node_id in required_ids:
            _require(
                result is True,
                f"Graph {selected}: precondition failed: {node_id}.",
                code=ErrorCode.PRECONDITION_FAILED,
                category=ErrorCategory.EXECUTION,
                payload={"where": f"Graph {selected}", "node": node_id, "kind": "precondition"},
            )
        if node_trace is not None:
            node_trace.append((node_id, op, result))

    for ensured in graph.get("ensures", []):
        _require(
            values[(ensured, "value")] is True,
            f"Graph {selected}: postcondition failed: {ensured}.",
            code=ErrorCode.POSTCONDITION_FAILED,
            category=ErrorCategory.EXECUTION,
            payload={"where": f"Graph {selected}", "node": ensured, "kind": "postcondition"},
        )
    result: dict[str, Any] = {}
    for output_name, ref in graph.get("outputs", {}).items():
        producer, value_name = _split_ref(ref, f"graph output {output_name}")
        result[output_name] = numeric.export(values[(producer, value_name)])
    return result


I32_MIN = INTEGER_RANGES["i32"][0]
I32_MAX = INTEGER_RANGES["i32"][1]
