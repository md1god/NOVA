"""Experimental NOVA -> Python source backend (v0.1 subset).

This is a *conformance and lowering experiment*, not a native backend and not a performance
claim. It validates the whole module with the reference validator, lowers the selected graph
to straight-line Python in topological order, and executes it with no builtins. Generated code
contains only constants taken from validated literals; node ids appear solely inside string
literals, never as identifiers or expressions.

The executor ``execute_module_compiled`` preserves graph, capability, input, validation-limit, and
cancellation-check arguments. It does not implement the interpreter's optional node-trace or
execution-budget arguments.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable, Mapping

from . import bytes as bytes_mod, files as files_mod, int64, loops, numeric, platform_ops, regions, strings as strings_mod, uint64, ngram
from .core import (
    SOURCE_OPS, read_source,
    ARABIC_NORMALIZATION_FORM, default_graph_name,
    DEFAULT_LIMITS, I32_MAX, I32_MIN, OP_EFFECTS, Limits, OPS, Capability, NovaError,
    _ExecutionBudgetState, _charge_region_work, _end_failed_run, _split_ref, bind_inputs,
    i32_div, i32_rem, normalize_arabic, validate_module, wrap_i32,
)
from .errors import ErrorCategory, ErrorCode

_ARITH = {
    "core.i32.add.checked": "+",
    "core.i32.sub.checked": "-",
    "core.i32.mul.checked": "*",
}
_WRAPPING = {"core.i32.add.wrapping": "+", "core.i32.sub.wrapping": "-", "core.i32.mul.wrapping": "*"}
_COMPARE = {"core.i32.eq": "==", "core.i32.ne": "!=", "core.i32.lt": "<", "core.i32.le": "<=",
            "core.i32.gt": ">", "core.i32.ge": ">="}
_BOOLEAN = {"core.bool.and": "{0} and {1}", "core.bool.or": "{0} or {1}", "core.bool.not": "not {0}"}
_DIVISION = {"core.i32.div.checked": "_div", "core.i32.rem.checked": "_rem"}


def _check_cancelled(cancelled: Callable[[], bool] | None, where: str) -> None:
    if cancelled is not None and cancelled():
        raise NovaError(
            f"{where}: execution cancelled.",
            code=ErrorCode.CANCELLED,
            category=ErrorCategory.CANCELLATION,
            payload={"where": where},
        )


def _grant(grants: Mapping[str, Any], name: str, authority: str, where: str) -> Capability:
    grant = grants.get(name)
    if not isinstance(grant, Capability):
        raise NovaError(
            f"{where}: capability {name} was not granted.",
            code=ErrorCode.CAPABILITY_MISSING,
            category=ErrorCategory.CAPABILITY,
            payload={"where": where, "capability": name, "authority": authority},
        )
    if grant.revoked:
        raise NovaError(
            f"{where}: capability {name} was revoked.",
            code=ErrorCode.CAPABILITY_REVOKED,
            category=ErrorCategory.CAPABILITY,
            payload={"where": where, "capability": name, "authority": authority},
        )
    if grant.authority != authority:
        raise NovaError(
            f"{where}: capability {name} carries {grant.authority}, expected {authority}.",
            code=ErrorCode.CAPABILITY_AUTHORITY,
            category=ErrorCategory.CAPABILITY,
            payload={"where": where, "capability": name, "expected": authority, "actual": grant.authority},
        )
    return grant


@dataclass(frozen=True)
class CompiledGraph:
    name: str
    source: str
    declared_inputs: Mapping[str, str] = field(default_factory=dict)
    input_attributes: Mapping[str, Any] = field(default_factory=dict)
    folds: Mapping[str, Any] = field(default_factory=dict)
    limits: Any = field(default=None, compare=False)
    conditionals: Mapping[str, tuple["CompiledGraph", "CompiledGraph"]] = field(default_factory=dict, kw_only=True)
    node_count: int = field(default=0, kw_only=True, compare=False)
    _run: Any = field(default=None, repr=False, compare=False)

    def __post_init__(self) -> None:
        # Compile the generated source once; ``run`` then only executes it.
        namespace: dict[str, Any] = {
            "__builtins__": {}, "NovaError": NovaError, "ErrorCode": ErrorCode, "ErrorCategory": ErrorCategory, "_grant": _grant,
            "_bind": self._bind, "_wrap": wrap_i32, "I32_MIN": I32_MIN, "I32_MAX": I32_MAX, "_div": i32_div, "_rem": i32_rem,
            "_check_cancelled": _check_cancelled,
            "_num": lambda op, args, where: numeric.evaluate(op, args, where, self.limits or DEFAULT_LIMITS),
            "_out": numeric.export, "_i64": int64.evaluate, "_u64": uint64.evaluate, "_fold": self._fold,
            "_branch": self._branch,
            "_str_norm_arabic": lambda value, where: normalize_arabic(value, ARABIC_NORMALIZATION_FORM),
            "_ngram": lambda op, args, where: ngram.evaluate(
                op, args, where,
                max_array_length=(self.limits or DEFAULT_LIMITS).max_array_length,
                normalize_arabic=normalize_arabic,
            ),
            "_bytes": lambda op, args, where: bytes_mod.evaluate(op, args, where, (self.limits or DEFAULT_LIMITS).max_array_length),
            "_str": lambda op, args, where: strings_mod.evaluate(op, args, where, (self.limits or DEFAULT_LIMITS).max_array_length),
            "_source": read_source,
            "_file_read": lambda scope, path, max_bytes, where: files_mod.read_file_bytes(
                scope, path, max_bytes, where, max_array_length=(self.limits or DEFAULT_LIMITS).max_array_length),
            "_platform": lambda op, args, grant, where: platform_ops.evaluate(
                op, list(args), grant, where, (self.limits or DEFAULT_LIMITS).max_array_length),
        }
        exec(compile(self.source, f"<nova:{self.name}>", "exec"), namespace)  # noqa: S102 - validated, literal-only source
        object.__setattr__(self, "_run", namespace["run"])

    def _fold(self, node_id: str, state: dict,
              cancelled: Callable[[], bool] | None = None,
              region_state: _ExecutionBudgetState | None = None) -> Any:
        attrs, body = self.folds[node_id]
        where = f"Node {node_id}"
        return loops.run(
            attrs, state,
            lambda st: body.run({}, st, cancelled=cancelled, _region_state=region_state),
            lambda: None, where,
            cancel_check=lambda: _check_cancelled(cancelled, where),
        )

    def _branch(self, node_id: str, condition: bool, inputs: Mapping[str, Any],
                cancelled: Callable[[], bool] | None = None,
                region_state: _ExecutionBudgetState | None = None) -> Any:
        then_graph, else_graph = self.conditionals[node_id]
        selected = then_graph if condition else else_graph
        if region_state is None:
            region_state = _ExecutionBudgetState()
        _charge_region_work(
            node_id, selected.name, selected.node_count, region_state,
            self.limits or DEFAULT_LIMITS,
        )
        return selected.run({}, inputs, cancelled=cancelled, _region_state=region_state)["value"]

    def _bind(self, inputs: Mapping[str, Any] | None) -> dict[str, Any]:
        stub = {"name": self.name, "nodes": [
            {"id": name, "op": "core.input", "outputs": {"value": value_type},
             **({"attributes": self.input_attributes[name]} if name in self.input_attributes else {})}
            for name, value_type in self.declared_inputs.items()]}
        return bind_inputs(stub, inputs, self.limits)

    def run(self, capabilities: Mapping[str, Capability] | None = None,
            inputs: Mapping[str, Any] | None = None,
            cancelled: Callable[[], bool] | None = None,
            *, _region_state: _ExecutionBudgetState | None = None) -> dict[str, Any]:
        region_state = _region_state if _region_state is not None else _ExecutionBudgetState()
        try:
            return self._run(dict(capabilities or {}), inputs, cancelled, region_state)
        except BaseException as error:
            _end_failed_run(error, region_state)
            raise


def compile_graph(module: dict[str, Any], graph_name: str | None = None,
                  limits: Limits | None = None, *,
                  _orders: Mapping[str, list[str]] | None = None,
                  _cache: dict[str, CompiledGraph] | None = None) -> CompiledGraph:
    # Nested region graphs share one validated order map and one compilation cache.
    # This avoids repeatedly validating/recompiling shared region subgraphs.
    orders = validate_module(module, limits) if _orders is None else _orders
    cache = {} if _cache is None else _cache
    graphs = {graph["name"]: graph for graph in module["graphs"]}
    selected = default_graph_name(list(graphs)) if graph_name is None else graph_name
    if selected not in graphs:
        raise NovaError(f"Unknown graph {selected!r}.")
    if selected in cache:
        return cache[selected]
    graph = graphs[selected]
    nodes = {node["id"]: node for node in graph["nodes"]}
    var = {node_id: f"n{i}" for i, node_id in enumerate(orders[selected])}

    def ref(raw: Any, node_id: str) -> str:
        producer, _ = _split_ref(raw, node_id)
        return var[producer]

    required = set(graph.get("requires", []))

    def contract(node_id: str, target: str) -> None:
        if node_id in required:
            message = f"Graph {selected}: precondition failed: {node_id}."
            payload = {"where": f"Graph {selected}", "node": node_id, "kind": "precondition"}
            lines.append(
                f"    if {target} is not True:\n"
                f"        raise NovaError({message!r}, code=ErrorCode.PRECONDITION_FAILED, category=ErrorCategory.EXECUTION, payload={payload!r})"
            )

    folds: dict[str, Any] = {}
    conditionals: dict[str, tuple[CompiledGraph, CompiledGraph]] = {}
    lines = ["def run(grants, inputs, cancelled, region_state):", "    bound = _bind(inputs)"]
    for cap_name, authority in graph.get("capabilities", {}).items():
        lines.append(f"    _grant(grants, {cap_name!r}, {authority!r}, {('Graph ' + selected)!r})")
    for node_id in orders[selected]:
        node, target, where = nodes[node_id], var[node_id], f"Node {node_id}"
        op = node["op"]
        lines.append(f"    _check_cancelled(cancelled, {where!r})")
        if op == "core.input":
            lines.append(f"    {target} = bound[{node_id!r}]")
            contract(node_id, target)
            continue
        if op == "core.const":
            if node["outputs"]["value"] == "bytes":
                value = bytes_mod.to_bytes(node["attributes"]["value"], where,
                                           (limits or DEFAULT_LIMITS).max_array_length)
            else:
                value = numeric.normalize(node["attributes"]["value"], node["outputs"]["value"], where,
                                          (limits or DEFAULT_LIMITS).max_array_length)
            lines.append(f"    {target} = {value!r}")
            contract(node_id, target)
            continue
        if op == regions.IF_OP:
            attrs = node["attributes"]
            conditionals[node_id] = (
                compile_graph(module, attrs["then"], limits, _orders=orders, _cache=cache),
                compile_graph(module, attrs["else"], limits, _orders=orders, _cache=cache),
            )
            condition = ref(node["inputs"]["condition"], node_id)
            pairs = ", ".join(
                f"{key!r}: {ref(raw, node_id)}"
                for key, raw in node["inputs"].items() if key != "condition"
            )
            lines.append(f"    {target} = _branch({node_id!r}, {condition}, {{{pairs}}}, cancelled, region_state)")
            contract(node_id, target)
            continue
        if op == loops.LOOP_OP:
            folds[node_id] = (node["attributes"], compile_graph(module, node["attributes"]["body"], limits, _orders=orders, _cache=cache))
            pairs = ", ".join(f"{key!r}: {ref(raw, node_id)}" for key, raw in node["inputs"].items())
            lines.append(f"    {target} = _fold({node_id!r}, {{{pairs}}}, cancelled, region_state)")
            contract(node_id, target)
            continue
        args = [ref(node["inputs"][key], node_id) for key in OPS[op][0]]
        if op in _ARITH:
            lines.append(f"    {target} = {args[0]} {_ARITH[op]} {args[1]}")
            lines.append(f"    if not (I32_MIN <= {target} <= I32_MAX):")
            lines.append(
                f"        raise NovaError({where + ': checked arithmetic overflow.'!r}, "
                f"code=ErrorCode.OVERFLOW, category=ErrorCategory.EXECUTION, "
                f"payload={{'where': {where!r}, 'op': {op!r}}})"
            )
        elif op in _WRAPPING:
            lines.append(f"    {target} = _wrap({args[0]} {_WRAPPING[op]} {args[1]})")
        elif op in _BOOLEAN:
            lines.append(f"    {target} = {_BOOLEAN[op].format(*args)}")
        elif op in _DIVISION:
            lines.append(f"    {target} = {_DIVISION[op]}({args[0]}, {args[1]}, {where!r})")
            if op == "core.i32.div.checked":  # INT_MIN / -1 does not fit in i32
                lines.append(f"    if not (I32_MIN <= {target} <= I32_MAX):")
                lines.append(
                    f"        raise NovaError({where + ': checked arithmetic overflow.'!r}, "
                    f"code=ErrorCode.OVERFLOW, category=ErrorCategory.EXECUTION, "
                    f"payload={{'where': {where!r}, 'op': {op!r}}})"
                )
        elif op in _COMPARE:
            lines.append(f"    {target} = {args[0]} {_COMPARE[op]} {args[1]}")
        elif op == "core.bool.select":
            lines.append(f"    {target} = {args[1]} if {args[0]} else {args[2]}")
        elif op == "core.i32.trace":
            authority = OP_EFFECTS[op]["requires"]
            lines.append(f"    _g = _grant(grants, {node['capability']!r}, {authority!r}, {where!r})")
            lines.append(f"    if _g.handler is not None:\n        _g.handler({args[0]})")
            lines.append(f"    region_state.effects.append(({node_id!r}, {op!r}))")
            lines.append(f"    {target} = {args[0]}")
        elif op in SOURCE_OPS:
            authority = OP_EFFECTS[op]["requires"]
            lines.append(f"    _g = _grant(grants, {node['capability']!r}, {authority!r}, {where!r})")
            lines.append(f"    {target} = _source(_g, {where!r})")
            lines.append(f"    region_state.effects.append(({node_id!r}, {op!r}))")
        elif op == "core.file.read.bytes":
            authority = OP_EFFECTS[op]["requires"]
            lines.append(f"    _g = _grant(grants, {node['capability']!r}, {authority!r}, {where!r})")
            lines.append(f"    {target} = _file_read(_g.scope, {args[0]}, {args[1]}, {where!r})")
            lines.append(f"    region_state.effects.append(({node_id!r}, {op!r}))")
        elif op in platform_ops.PLATFORM_OPS:
            authority = OP_EFFECTS[op]["requires"]
            lines.append(f"    _g = _grant(grants, {node['capability']!r}, {authority!r}, {where!r})")
            lines.append(f"    {target} = _platform({op!r}, ({''.join(a + ', ' for a in args)}), _g, {where!r})")
            lines.append(f"    region_state.effects.append(({node_id!r}, {op!r}))")
        elif op == "core.str.eq":
            lines.append(f"    {target} = {args[0]} == {args[1]}")
        elif op == "core.str.normalize_arabic.arabic_1":
            lines.append(f"    {target} = _str_norm_arabic({args[0]}, {where!r})")
        elif op in strings_mod.STR_OPS:
            lines.append(f"    {target} = _str({op!r}, ({''.join(a + ', ' for a in args)}), {where!r})")
        elif op in ngram.TEXT_FREQUENCY_OPS:
            lines.append(f"    {target} = _ngram({op!r}, ({''.join(a + ', ' for a in args)}), {where!r})")
        elif op in bytes_mod.BYTES_OPS:
            lines.append(f"    {target} = _bytes({op!r}, ({''.join(a + ', ' for a in args)}), {where!r})")
        elif op in int64.I64_OPS:
            lines.append(f"    {target} = _i64({op!r}, ({''.join(a + ', ' for a in args)}), {where!r})")
        elif op in uint64.U64_OPS:
            lines.append(f"    {target} = _u64({op!r}, ({''.join(a + ', ' for a in args)}), {where!r})")
        elif op in numeric.NUM_OPS:
            lines.append(f"    {target} = _num({op!r}, ({''.join(a + ', ' for a in args)}), {where!r})")
        else:  # unreachable: validate_module rejects unknown operations
            raise NovaError(
                f"Unsupported operation {op!r}.",
                code=ErrorCode.UNSUPPORTED_OPERATION,
                category=ErrorCategory.UNSUPPORTED,
                payload={"op": op},
            )
        contract(node_id, target)
    for ensured in graph.get("ensures", []):
        message = f"Graph {selected}: postcondition failed: {ensured}."
        payload = {"where": f"Graph {selected}", "node": ensured, "kind": "postcondition"}
        lines.append(
            f"    if {var[ensured]} is not True:\n"
            f"        raise NovaError({message!r}, code=ErrorCode.POSTCONDITION_FAILED, category=ErrorCategory.EXECUTION, payload={payload!r})"
        )
    outputs = ", ".join(f"{name!r}: _out({ref(raw, name)})" for name, raw in graph.get("outputs", {}).items())
    lines.append(f"    return {{{outputs}}}")
    declared = {node["id"]: node["outputs"]["value"] for node in graph["nodes"] if node["op"] == "core.input"}
    input_attributes = {node["id"]: node["attributes"] for node in graph["nodes"]
                        if node["op"] == "core.input" and node.get("attributes")}
    compiled = CompiledGraph(selected, "\n".join(lines) + "\n", declared, input_attributes, folds, limits,
                              conditionals=conditionals, node_count=len(graph["nodes"]))
    cache[selected] = compiled
    return compiled


def execute_module_compiled(module: dict[str, Any], graph_name: str | None = None,
                            capabilities: Mapping[str, Capability] | None = None,
                            inputs: Mapping[str, Any] | None = None,
                            limits: Limits | None = None,
                            cancelled: Callable[[], bool] | None = None,
                            auto_release_capabilities: bool = False) -> dict[str, Any]:
    """Lower the selected graph to Python and execute it with optional cancellation safe points.

    When ``auto_release_capabilities`` is true, granted capabilities are released in
    deterministic order on both success and failure (original execution errors win).
    """
    from .core import release_capabilities
    grants = dict(capabilities or {})
    error: BaseException | None = None
    result: dict[str, Any] | None = None
    try:
        result = compile_graph(module, graph_name, limits).run(grants, inputs, cancelled)
    except BaseException as exc:
        error = exc
    if auto_release_capabilities:
        try:
            release_capabilities(grants)
        except Exception:
            if error is None:
                raise
    if error is not None:
        raise error
    return result
