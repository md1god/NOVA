"""Small reference validator and interpreter for NOVA Core Graph v0.1.

This is an experimental semantic prototype, not a production sandbox.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any


class NovaError(Exception):
    """A parse, validation, or execution error in a NOVA module."""


# Operation signatures are deliberately small and closed in this prototype.
OPS = {
    "core.const": ((), ("value",)),
    "core.i32.add.checked": (("i32", "i32"), ("i32",)),
    "core.i32.sub.checked": (("i32", "i32"), ("i32",)),
    "core.i32.mul.checked": (("i32", "i32"), ("i32",)),
    "core.i32.eq": (("i32", "i32"), ("bool",)),
    "core.i32.lt": (("i32", "i32"), ("bool",)),
    "core.bool.select": (("bool", "same", "same"), ("same",)),
}
I32_MIN = -(2**31)
I32_MAX = 2**31 - 1


def load_module(source: str | Path | dict[str, Any]) -> dict[str, Any]:
    """Load a NOVA JSON interchange module from a path, JSON string, or dict."""
    if isinstance(source, dict):
        return source
    if isinstance(source, Path):
        raw = source.read_text(encoding="utf-8")
    else:
        candidate = Path(source)
        if "\n" not in source and candidate.exists():
            raw = candidate.read_text(encoding="utf-8")
        else:
            raw = source
    try:
        data = json.loads(raw)
    except (json.JSONDecodeError, TypeError) as exc:
        raise NovaError(f"Invalid NOVA JSON: {exc}") from exc
    if not isinstance(data, dict):
        raise NovaError("A NOVA module must be a JSON object.")
    return data


def _require(condition: bool, message: str) -> None:
    if not condition:
        raise NovaError(message)


def _split_ref(ref: Any, node_id: str) -> tuple[str, str]:
    _require(isinstance(ref, str) and "." in ref,
             f"Node {node_id}: input references must use node_id.output_name.")
    producer, output = ref.split(".", 1)
    _require(bool(producer) and bool(output),
             f"Node {node_id}: invalid value reference {ref!r}.")
    return producer, output


def _i32(value: Any, where: str) -> int:
    _require(type(value) is int and I32_MIN <= value <= I32_MAX,
             f"{where}: expected a signed 32-bit integer.")
    return value


def validate_module(module: dict[str, Any]) -> dict[str, list[str]]:
    """Validate structure, operation versions, types, references, and cycles.

    Returns a graph-name to topological-node-order mapping.
    """
    _require(module.get("format") == "nova.graph/0.1",
             "Unsupported or missing format; expected nova.graph/0.1.")
    graphs = module.get("graphs")
    _require(isinstance(graphs, list) and graphs,
             "Module must contain a non-empty graphs array.")

    orders: dict[str, list[str]] = {}
    graph_names: set[str] = set()

    for graph in graphs:
        _require(isinstance(graph, dict), "Each graph must be an object.")
        name = graph.get("name")
        _require(isinstance(name, str) and name, "Each graph needs a name.")
        _require(name not in graph_names, f"Duplicate graph name: {name}.")
        graph_names.add(name)

        nodes = graph.get("nodes")
        _require(isinstance(nodes, list), f"Graph {name}: nodes must be an array.")
        by_id: dict[str, dict[str, Any]] = {}
        for node in nodes:
            _require(isinstance(node, dict), f"Graph {name}: each node must be an object.")
            node_id = node.get("id")
            _require(isinstance(node_id, str) and node_id,
                     f"Graph {name}: every node needs a non-empty id.")
            _require(node_id not in by_id, f"Graph {name}: duplicate node id {node_id}.")
            by_id[node_id] = node

        output_types: dict[tuple[str, str], str] = {}
        dependencies: dict[str, set[str]] = {node_id: set() for node_id in by_id}

        for node_id, node in by_id.items():
            op = node.get("op")
            _require(op in OPS, f"Graph {name}, node {node_id}: unknown operation {op!r}.")
            _require(node.get("version") == 1,
                     f"Graph {name}, node {node_id}: unsupported operation version.")
            inputs = node.get("inputs", {})
            outputs = node.get("outputs")
            attrs = node.get("attributes", {})
            _require(isinstance(inputs, dict), f"Node {node_id}: inputs must be an object.")
            _require(isinstance(outputs, dict), f"Node {node_id}: outputs must be an object.")
            _require(isinstance(attrs, dict), f"Node {node_id}: attributes must be an object.")

            if op == "core.const":
                _require(set(inputs) == set(), f"Node {node_id}: const takes no inputs.")
                _require(set(outputs) == {"value"}, f"Node {node_id}: const outputs value only.")
                value_type = outputs["value"]
                _require(value_type in {"bool", "i32", "i64", "u32", "u64", "f32", "f64"},
                         f"Node {node_id}: unsupported constant type {value_type!r}.")
                value = attrs.get("value")
                if value_type == "bool":
                    _require(type(value) is bool, f"Node {node_id}: expected bool constant.")
                elif value_type == "i32":
                    _i32(value, f"Node {node_id}")
                elif value_type in {"i64", "u32", "u64"}:
                    _require(type(value) is int, f"Node {node_id}: expected integer constant.")
                    if value_type.startswith("u"):
                        _require(value >= 0, f"Node {node_id}: unsigned constant cannot be negative.")
                else:
                    _require(type(value) in {int, float}, f"Node {node_id}: expected numeric constant.")
                output_types[(node_id, "value")] = value_type
                continue

            expected_inputs, expected_outputs = OPS[op]
            _require(len(inputs) == len(expected_inputs),
                     f"Node {node_id}: {op} expects {len(expected_inputs)} inputs.")
            _require(set(outputs) == {"value"},
                     f"Node {node_id}: {op} must declare one output named value.")
            _require(outputs["value"] in {"bool", "i32"},
                     f"Node {node_id}: unsupported output type.")
            for input_name, ref in inputs.items():
                producer, output_name = _split_ref(ref, node_id)
                _require(producer in by_id,
                         f"Node {node_id}: missing producer node {producer}.")
                dependencies[node_id].add(producer)
                # Type checks are performed after all producer outputs are indexed.
            output_types[(node_id, "value")] = outputs["value"]

        # Check references and operation signatures after indexing all outputs.
        for node_id, node in by_id.items():
            op = node["op"]
            if op == "core.const":
                continue
            input_types: list[str] = []
            for ref in node["inputs"].values():
                producer, output_name = _split_ref(ref, node_id)
                _require((producer, output_name) in output_types,
                         f"Node {node_id}: producer {producer} has no output {output_name}.")
                input_types.append(output_types[(producer, output_name)])
            expected_inputs, _ = OPS[op]
            if op == "core.bool.select":
                _require(input_types[0] == "bool" and input_types[1] == input_types[2],
                         f"Node {node_id}: select expects bool, T, T.")
                _require(node["outputs"]["value"] == input_types[1],
                         f"Node {node_id}: select output type must match selected values.")
            else:
                _require(tuple(input_types) == expected_inputs,
                         f"Node {node_id}: {op} expects inputs {expected_inputs}, got {tuple(input_types)}.")
                _require(node["outputs"]["value"] == OPS[op][1][0],
                         f"Node {node_id}: incorrect output type for {op}.")

        # Kahn topological sort; self-dependencies and cycles are rejected.
        remaining = {key: set(value) for key, value in dependencies.items()}
        order: list[str] = []
        ready = sorted(key for key, deps in remaining.items() if not deps)
        while ready:
            current = ready.pop(0)
            order.append(current)
            for other in remaining:
                if current in remaining[other]:
                    remaining[other].remove(current)
                    if not remaining[other] and other not in order and other not in ready:
                        ready.append(other)
            ready.sort()
        _require(len(order) == len(by_id),
                 f"Graph {name}: dependency cycle detected.")

        graph_outputs = graph.get("outputs", {})
        _require(isinstance(graph_outputs, dict), f"Graph {name}: outputs must be an object.")
        for output_name, ref in graph_outputs.items():
            producer, value_name = _split_ref(ref, f"graph output {output_name}")
            _require((producer, value_name) in output_types,
                     f"Graph {name}: invalid graph output reference {ref!r}.")

        orders[name] = order

    return orders


def execute_module(module: dict[str, Any], graph_name: str | None = None) -> dict[str, Any]:
    """Validate and execute a graph using the small reference interpreter."""
    orders = validate_module(module)
    graphs = {graph["name"]: graph for graph in module["graphs"]}
    selected = graph_name or next(iter(graphs))
    _require(selected in graphs, f"Unknown graph {selected!r}.")
    graph = graphs[selected]
    nodes = {node["id"]: node for node in graph["nodes"]}
    values: dict[tuple[str, str], Any] = {}

    for node_id in orders[selected]:
        node = nodes[node_id]
        op = node["op"]
        attrs = node.get("attributes", {})
        if op == "core.const":
            result = attrs["value"]
        else:
            args = []
            for ref in node["inputs"].values():
                producer, output_name = _split_ref(ref, node_id)
                args.append(values[(producer, output_name)])
            if op == "core.i32.add.checked":
                result = args[0] + args[1]
            elif op == "core.i32.sub.checked":
                result = args[0] - args[1]
            elif op == "core.i32.mul.checked":
                result = args[0] * args[1]
            elif op == "core.i32.eq":
                result = args[0] == args[1]
            elif op == "core.i32.lt":
                result = args[0] < args[1]
            elif op == "core.bool.select":
                result = args[1] if args[0] else args[2]
            else:  # Defensive: validator should already have rejected this.
                raise NovaError(f"Unsupported operation {op!r}.")
            if op in {"core.i32.add.checked", "core.i32.sub.checked", "core.i32.mul.checked"}:
                _i32(result, f"Node {node_id}: checked arithmetic overflow")

        values[(node_id, "value")] = result

    result: dict[str, Any] = {}
    for output_name, ref in graph.get("outputs", {}).items():
        producer, value_name = _split_ref(ref, f"graph output {output_name}")
        result[output_name] = values[(producer, value_name)]
    return result
