"""Bounded data-dependent loops: ``core.loop.fold``.

A loop node names a *body graph* of the same module. The body's ``core.input`` nodes are the loop's state
variables and must match the loop node's inputs by name and type. The body outputs a bool ``continue`` and may
output ``next_<state>`` for any state variable it changes. An omitted next-state output carries that variable
forward unchanged. Semantics (identical in every executor):

    state = initial values
    repeat: evaluate body on state; if continue is false, the loop's value is state[result];
            otherwise, if max_iters advances have already happened, that is an error
            (the iteration limit is never a silent truncation); else update only supplied next values.

So a loop performs at most ``max_iters`` advances, always terminates, and fails closed. Body graphs may not
declare capabilities or contracts, contain loops, or reach array/statistical operations (including through
nested conditional regions). State may be scalar bool/i32/i64/f64 or bounded text values str/bytes, keeping
each body node's work bounded and making the interpreter's per-node loop budget meaningful.
"""
from __future__ import annotations

from typing import Any, Callable, Mapping

from .errors import ErrorCategory, ErrorCode, NovaError

LOOP_OP = "core.loop.fold"
STATE_TYPES = {"bool", "i32", "i64", "f64", "str", "bytes"}
MAX_ITERS_LIMIT = 1_000_000_000


def _require(condition: bool, message: str) -> None:
    if not condition:
        raise NovaError(message)


def check_attributes(node_id: str, attrs: Any) -> None:
    _require(isinstance(attrs, dict) and set(attrs) == {"body", "max_iters", "result"},
             f"Node {node_id}: {LOOP_OP} needs exactly the attributes body, max_iters and result.")
    _require(isinstance(attrs["body"], str) and isinstance(attrs["result"], str),
             f"Node {node_id}: body and result must be names.")
    _require(type(attrs["max_iters"]) is int and 1 <= attrs["max_iters"] <= MAX_ITERS_LIMIT,
             f"Node {node_id}: max_iters must be an integer from 1 to {MAX_ITERS_LIMIT}.")


def validate(node: dict, state_types: Mapping[str, str], graphs: Mapping[str, dict]) -> None:
    """Type-check a loop node against its body graph. ``state_types`` maps input names to initial value types."""
    node_id, attrs = node["id"], node["attributes"]
    where = f"Node {node_id}"
    body = graphs.get(attrs["body"])
    _require(isinstance(body, dict), f"{where}: unknown or malformed body graph {attrs['body']!r}.")
    body_nodes = body.get("nodes")
    _require(isinstance(body_nodes, list), f"{where}: loop body nodes must be an array.")
    _require(not body.get("capabilities") and not body.get("requires") and not body.get("ensures"),
             f"{where}: a loop body may not declare capabilities or contracts.")
    for body_node in body_nodes:
        _require(isinstance(body_node, dict), f"{where}: every loop body node must be an object.")
        _require(isinstance(body_node.get("id"), str) and bool(body_node["id"].strip()),
                 f"{where}: every loop body node must have a non-empty id.")
        _require(isinstance(body_node.get("op"), str),
                 f"{where}: every loop body node must have an operation name.")
        _require(not body_node["op"].startswith(("core.stats.", "core.f64a.", "core.tensor.", "core.stream.")),
                 f"{where}: loop bodies may not contain array or statistical operations "
                 f"(node {body_node['id']} uses {body_node['op']}).")
        _require(isinstance(body_node.get("outputs"), dict)
                 and isinstance(body_node["outputs"].get("value"), str),
                 f"{where}: every loop body node must declare a value output.")
    _require(all(n.get("op") != LOOP_OP for n in body_nodes), f"{where}: loops cannot be nested.")

    # A conditional node inside a loop executes one of its region graphs on every
    # iteration. Inspect the transitive region DAG as well: otherwise a scalar-output
    # statistical operation could be hidden one level below the loop body.
    checked_regions: set[str] = set()

    def check_region_graph(graph_name: str) -> None:
        if graph_name in checked_regions:
            return
        checked_regions.add(graph_name)
        region = graphs.get(graph_name)
        _require(isinstance(region, dict) and isinstance(region.get("nodes"), list),
                 f"{where}: conditional region {graph_name!r} is missing or malformed.")
        _require(not region.get("capabilities") and not region.get("requires") and not region.get("ensures"),
                 f"{where}: conditional regions inside a loop may not declare capabilities or contracts.")
        for region_node in region["nodes"]:
            _require(isinstance(region_node, dict) and isinstance(region_node.get("op"), str),
                     f"{where}: conditional region {graph_name!r} contains a malformed node.")
            region_op = region_node["op"]
            _require(not region_op.startswith(("core.stats.", "core.f64a.", "core.tensor.", "core.stream.")),
                     f"{where}: loop bodies may not reach array or statistical operations "
                     f"(region {graph_name!r}, node {region_node.get('id')!r} uses {region_op}).")
            if region_op == "core.region.if":
                attrs = region_node.get("attributes")
                _require(isinstance(attrs, dict) and all(isinstance(attrs.get(k), str) for k in ("then", "else")),
                         f"{where}: conditional region {graph_name!r} has malformed branch references.")
                check_region_graph(attrs["then"])
                check_region_graph(attrs["else"])

    for body_node in body_nodes:
        if body_node.get("op") == "core.region.if":
            region_attrs = body_node.get("attributes")
            _require(isinstance(region_attrs, dict) and all(isinstance(region_attrs.get(k), str) for k in ("then", "else")),
                     f"{where}: loop body has malformed conditional branch references.")
            check_region_graph(region_attrs["then"])
            check_region_graph(region_attrs["else"])
    _require(all(n["outputs"]["value"] in STATE_TYPES for n in body_nodes),
             f"{where}: loop bodies may only use scalar values or bounded text values (bool, i32, i64, f64, str or bytes).")
    _require(state_types and set(state_types.values()) <= STATE_TYPES,
             f"{where}: loop state must be scalar or text values (bool, i32, i64, f64, str or bytes).")
    declared = {n["id"]: n["outputs"]["value"] for n in body["nodes"] if n["op"] == "core.input"}
    _require(declared == dict(state_types),
             f"{where}: body inputs must match the loop's inputs by name and type.")
    by_id = {n["id"]: n for n in body["nodes"]}
    outs = body.get("outputs", {})
    _require(isinstance(outs, dict), f"{where}: loop body outputs must be an object.")
    allowed = {"continue"} | {f"next_{name}" for name in state_types}
    _require("continue" in outs and set(outs) <= allowed,
             f"{where}: body must output continue and may output next_<state> only for declared state variables.")
    for name, ref in outs.items():
        _require(isinstance(ref, str) and ref.count(".") == 1,
                 f"{where}: body output {name} must reference node_id.value.")
        producer, output_name = ref.split(".", 1)
        _require(bool(producer) and output_name == "value" and producer in by_id,
                 f"{where}: body output {name} has invalid reference {ref!r}.")
        want = "bool" if name == "continue" else state_types[name[5:]]
        _require(by_id[producer]["outputs"]["value"] == want,
                 f"{where}: body output {name} must be {want}.")
    _require(attrs["result"] in state_types, f"{where}: result must name a state variable.")
    _require(node["outputs"]["value"] == state_types[attrs["result"]],
             f"{where}: loop output type must equal the type of state {attrs['result']}.")


def run(attrs: Mapping[str, Any], state: dict, body_run: Callable[[dict], Mapping[str, Any]],
        charge: Callable[[], None], where: str,
        cancel_check: Callable[[], None] | None = None) -> Any:
    for advance in range(attrs["max_iters"] + 1):
        if cancel_check is not None:
            cancel_check()
        charge()
        out = body_run(state)
        if out["continue"] is not True:
            return state[attrs["result"]]
        if advance == attrs["max_iters"]:
            raise NovaError(
                f"{where}: iteration limit of {attrs['max_iters']} reached while the loop still continues.",
                code=ErrorCode.ITERATION_LIMIT_EXCEEDED,
                category=ErrorCategory.RESOURCE,
                payload={"where": where, "limit": int(attrs["max_iters"]), "kind": "iteration_limit"},
            )
        state = {name: out.get(f"next_{name}", state[name]) for name in state}
    raise AssertionError("unreachable")
