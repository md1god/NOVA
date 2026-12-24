"""Experimental pure conditional regions for NOVA Core Graph v0.1.

core.region.if evaluates exactly one of two explicitly named, statically checked
regions. Both regions share a scalar input signature and one scalar value result.
This is a deliberately narrow experiment, not the general Core v1 control-flow model.
"""
from __future__ import annotations

from typing import Any, Mapping

from .errors import NovaError
from . import loops

IF_OP = "core.region.if"
STATE_TYPES = {"bool", "i32", "i64", "f64"}


def _require(condition: bool, message: str) -> None:
    if not condition:
        raise NovaError(message)


def check_attributes(node_id: str, attrs: Any) -> None:
    _require(isinstance(attrs, dict) and set(attrs) == {"then", "else"},
             f"Node {node_id}: {IF_OP} needs exactly the attributes then and else.")
    _require(all(isinstance(attrs[key], str) and attrs[key].strip() for key in ("then", "else")),
             f"Node {node_id}: then and else must be non-empty graph names.")


def validate(node: dict[str, Any], input_types: Mapping[str, str],
             graphs: Mapping[str, dict[str, Any]]) -> None:
    """Validate both pure regions, their explicit arguments, and their single result."""
    node_id = node["id"]
    where = f"Node {node_id}"
    attrs = node["attributes"]
    check_attributes(node_id, attrs)

    _require("condition" in input_types and input_types["condition"] == "bool",
             f"{where}: {IF_OP} requires a bool input named condition.")
    argument_types = {key: value for key, value in input_types.items() if key != "condition"}
    _require(set(argument_types.values()) <= STATE_TYPES,
             f"{where}: conditional arguments must be scalar bool, i32, i64 or f64 values.")

    result_types: list[str] = []
    for branch_key in ("then", "else"):
        branch_name = attrs[branch_key]
        body = graphs.get(branch_name)
        _require(isinstance(body, dict),
                 f"{where}: unknown or malformed {branch_key} region {branch_name!r}.")
        _require(not body.get("capabilities") and not body.get("requires") and not body.get("ensures"),
                 f"{where}: conditional regions may not declare capabilities or contracts.")
        body_nodes = body.get("nodes")
        _require(isinstance(body_nodes, list), f"{where}: region {branch_name!r} nodes must be an array.")
        for body_node in body_nodes:
            _require(isinstance(body_node, dict), f"{where}: every region node must be an object.")
            _require(isinstance(body_node.get("id"), str) and bool(body_node["id"].strip()),
                     f"{where}: every region node must have a non-empty id.")
            _require(isinstance(body_node.get("op"), str),
                     f"{where}: every region node must have an operation name.")
            _require(isinstance(body_node.get("outputs"), dict)
                     and isinstance(body_node["outputs"].get("value"), str),
                     f"{where}: every region node must declare a value output.")
            _require(body_node["outputs"]["value"] in STATE_TYPES,
                     f"{where}: conditional regions may only produce scalar bool/i32/i64/f64 values.")
            _require(body_node.get("op") not in {loops.LOOP_OP, IF_OP, "core.i32.trace"},
                     f"{where}: nested control flow and effects are not supported inside conditional regions.")

        declared = {
            body_node["id"]: body_node["outputs"]["value"]
            for body_node in body_nodes if body_node["op"] == "core.input"
        }
        _require(declared == dict(argument_types),
                 f"{where}: {branch_key} region inputs must match the conditional arguments by name and type.")

        outputs = body.get("outputs")
        _require(isinstance(outputs, dict) and set(outputs) == {"value"},
                 f"{where}: {branch_key} region must expose exactly one output named value.")
        ref = outputs["value"]
        _require(isinstance(ref, str) and ref.count(".") == 1,
                 f"{where}: {branch_key} region value must reference node_id.value.")
        producer, port = ref.split(".", 1)
        by_id = {body_node["id"]: body_node for body_node in body_nodes}
        _require(bool(producer) and port == "value" and producer in by_id,
                 f"{where}: {branch_key} region has invalid value reference {ref!r}.")
        result_types.append(by_id[producer]["outputs"]["value"])

    _require(result_types[0] == result_types[1],
             f"{where}: then and else regions must return the same type.")
    _require(node["outputs"]["value"] == result_types[0],
             f"{where}: conditional output type must match both region results.")
