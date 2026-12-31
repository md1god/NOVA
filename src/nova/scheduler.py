"""Dependency-aware scheduling and effect-aware ordering for NOVA Core graphs (U13-2).

This module exposes the scheduling/ordering analysis that NOVA Core uses:
- data dependencies are derived from node input references (``producer.output``);
- a deterministic topological order is computed (Kahn's algorithm, smallest id,
  with optional required/precondition roots scheduled first);
- conflicting effects are only allowed when an explicit dependency chain orders
  the effectful nodes (same rule as ``nova.core.validate_module``);
- parallel "waves" group nodes whose dependencies are all in earlier waves, giving
  a conservative dependency-aware execution plan.

It is a pure analysis layer. It does not execute nodes, mutate state, or prove
runtime safety beyond the checked graph/order properties.
"""
from __future__ import annotations

import heapq
from typing import Any, Mapping

from .errors import ErrorCategory, ErrorCode, NovaError

SCHEDULE_FORMAT = "nova.schedule/0.1"
MAX_GRAPH_NODES = 250_000


def _fail(message: str, *, name: str, code: str = ErrorCode.INVALID_INPUT) -> NovaError:
    return NovaError(
        f"Graph {name}: {message}",
        code=code,
        category=ErrorCategory.VALIDATION,
        payload={"graph": name},
    )


def _node_map(name: str, nodes: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    if not isinstance(nodes, list):
        raise _fail("nodes must be a list.", name=name)
    if len(nodes) > MAX_GRAPH_NODES:
        raise _fail(f"more than {MAX_GRAPH_NODES} nodes.", name=name)
    by_id: dict[str, dict[str, Any]] = {}
    for node in nodes:
        if not isinstance(node, dict):
            raise _fail("each node must be an object.", name=name)
        node_id = node.get("id")
        if not isinstance(node_id, str) or not node_id.strip():
            raise _fail("every node needs a non-empty id.", name=name)
        if node_id in by_id:
            raise _fail(f"duplicate node id {node_id}.", name=name)
        inputs = node.get("inputs", {})
        if not isinstance(inputs, dict):
            raise _fail(f"node {node_id}: inputs must be an object.", name=name)
        by_id[node_id] = node
    return by_id


def build_dependency_graph(name: str, nodes: list[dict[str, Any]]) -> dict[str, Any]:
    """Return node map, dependency edges, dependents, and unknown references.

    A dependency edge ``consumer <- producer`` exists when any input of
    ``consumer`` references ``producer.output``. Unknown producers are reported
    as ``(consumer, input_name, reference)`` and do not create edges.
    """
    by_id = _node_map(name, nodes)
    output_index: dict[tuple[str, str], str] = {}
    for node_id, node in by_id.items():
        outputs = node.get("outputs", {})
        if isinstance(outputs, dict):
            for output_name in outputs:
                output_index[(node_id, output_name)] = node_id

    dependencies: dict[str, set[str]] = {node_id: set() for node_id in by_id}
    dependents: dict[str, set[str]] = {node_id: set() for node_id in by_id}
    unknown: list[dict[str, str]] = []
    for node_id, node in by_id.items():
        inputs = node.get("inputs", {})
        for input_name, ref in inputs.items():
            if not isinstance(ref, str) or "." not in ref:
                unknown.append({"node": node_id, "input": str(input_name), "ref": str(ref)})
                continue
            producer, output_name = ref.rsplit(".", 1)
            if (producer, output_name) not in output_index:
                unknown.append({"node": node_id, "input": str(input_name), "ref": ref})
                continue
            if producer != node_id:
                dependencies[node_id].add(producer)
                dependents[producer].add(node_id)
    return {
        "nodes": by_id,
        "dependencies": dependencies,
        "dependents": dependents,
        "unknown_references": unknown,
    }


def topological_order(
    name: str,
    nodes: list[dict[str, Any]],
    *,
    required_roots: list[str] | tuple[str, ...] | None = None,
) -> dict[str, Any]:
    """Compute a deterministic dependency-aware topological order.

    ``required_roots`` are node ids whose dependency closures are scheduled before
    unrelated nodes (matching Core precondition ordering). Unknown roots are
    ignored here; Core validation owns root existence/type checks.
    """
    graph = build_dependency_graph(name, nodes)
    by_id = graph["nodes"]
    dependencies: dict[str, set[str]] = graph["dependencies"]
    dependents: dict[str, set[str]] = graph["dependents"]
    unknown = graph["unknown_references"]
    if unknown:
        first = unknown[0]
        raise _fail(
            f"node {first['node']}: input {first['input']!r} references unknown producer {first['ref']!r}.",
            name=name,
        )

    roots = [node_id for node_id in (required_roots or []) if isinstance(node_id, str) and node_id in by_id]
    urgent: set[str] = set()
    stack = list(roots)
    while stack:
        current = stack.pop()
        if current not in urgent:
            urgent.add(current)
            stack.extend(dependencies[current])
    priority = lambda key: (0 if key in urgent else 1, key)  # noqa: E731

    remaining = {node_id: len(deps) for node_id, deps in dependencies.items()}
    ready = [priority(node_id) for node_id, count in remaining.items() if count == 0]
    heapq.heapify(ready)
    order: list[str] = []
    while ready:
        current = heapq.heappop(ready)[1]
        order.append(current)
        for consumer in sorted(dependents[current]):
            remaining[consumer] -= 1
            if remaining[consumer] == 0:
                heapq.heappush(ready, priority(consumer))
    if len(order) != len(by_id):
        raise _fail("dependency cycle detected.", name=name, code=ErrorCode.INVALID_INPUT)

    return {
        "order": order,
        "dependencies": {node_id: sorted(deps) for node_id, deps in dependencies.items()},
        "dependents": {node_id: sorted(consumers) for node_id, consumers in dependents.items()},
        "urgent": sorted(urgent),
    }


def parallel_waves(order: list[str], dependencies: Mapping[str, set[str] | list[str]]) -> list[list[str]]:
    """Group a topological order into dependency-safe parallel waves.

    Nodes in the same wave have no direct or transitive dependency on each other
    (a node's deepest dependency depth + 1). Node ids inside each wave are sorted
    for deterministic output.
    """
    depth: dict[str, int] = {}
    waves_by_depth: dict[int, list[str]] = {}
    for node_id in order:
        deps = dependencies.get(node_id, ())
        node_depth = 1 + max((depth[dep] for dep in deps), default=-1)
        depth[node_id] = node_depth
        waves_by_depth.setdefault(node_depth, []).append(node_id)
    return [sorted(waves_by_depth[index]) for index in sorted(waves_by_depth)]


def check_effect_ordering(
    name: str,
    order: list[str],
    nodes_by_id: Mapping[str, dict[str, Any]],
    dependencies: Mapping[str, set[str] | list[str]],
    op_effects: Mapping[str, Mapping[str, Any]],
) -> list[dict[str, Any]]:
    """Return effect-ordering violations for conflicting effectful nodes.

    Two nodes conflict when they declare the same effect kind. A conflict is
    allowed only when the later node has the earlier node as an explicit
    dependency-chain ancestor (latest ancestor position equals the earlier node).
    This matches Core validation: unordered same-effect nodes fail closed.
    """
    deps_sets = {node_id: set(dependencies.get(node_id, ())) for node_id in order}
    position = {node_id: index for index, node_id in enumerate(order)}
    effect_kinds = {
        effect
        for node_id in order
        for effect in op_effects.get(nodes_by_id[node_id].get("op"), {}).get("effects", ())
    }
    latest_effect_at: dict[str, list[int]] = {effect: [-1] * len(order) for effect in effect_kinds}
    last_by_effect: dict[str, str] = {}
    violations: list[dict[str, Any]] = []

    for index, node_id in enumerate(order):
        latest_ancestors = {effect: -1 for effect in effect_kinds}
        for dep in deps_sets.get(node_id, set()):
            dep_index = position[dep]
            for effect in effect_kinds:
                candidate = latest_effect_at[effect][dep_index]
                if candidate > latest_ancestors[effect]:
                    latest_ancestors[effect] = candidate
        current_effects = tuple(op_effects.get(nodes_by_id[node_id].get("op"), {}).get("effects", ()))
        for effect in current_effects:
            previous = last_by_effect.get(effect)
            if previous is not None and latest_ancestors[effect] != position[previous]:
                violations.append(
                    {
                        "graph": name,
                        "effect": effect,
                        "first": previous,
                        "second": node_id,
                        "message": (
                            f"nodes {previous} and {node_id} both perform {effect} "
                            f"without an explicit ordering dependency"
                        ),
                    }
                )
            last_by_effect[effect] = node_id
        for effect in effect_kinds:
            latest_effect_at[effect][index] = index if effect in current_effects else latest_ancestors[effect]
    return violations


def schedule_graph(
    name: str,
    nodes: list[dict[str, Any]],
    *,
    op_effects: Mapping[str, Mapping[str, Any]] | None = None,
    required_roots: list[str] | tuple[str, ...] | None = None,
) -> dict[str, Any]:
    """Build a deterministic dependency-aware schedule plan for one graph.

    Returns a JSON-safe dict containing:
    - ``order``: topological node order;
    - ``waves``: parallelizable dependency-depth groups;
    - ``dependencies``/``dependents``: sorted adjacency lists;
    - ``effects``: declared effect kinds present in the graph;
    - ``effect_violations``: unordered conflicting effect pairs (empty when safe).
    """
    if not isinstance(name, str) or not name.strip():
        raise NovaError(
            "Graph name must be a non-empty string.",
            code=ErrorCode.INVALID_INPUT,
            category=ErrorCategory.VALIDATION,
        )
    topo = topological_order(name, nodes, required_roots=required_roots)
    by_id = _node_map(name, nodes)
    deps = {node_id: set(values) for node_id, values in topo["dependencies"].items()}
    order = topo["order"]
    effects_map = op_effects or {}
    violations = check_effect_ordering(name, order, by_id, deps, effects_map)
    effects = sorted(
        {
            effect
            for node_id in order
            for effect in effects_map.get(by_id[node_id].get("op"), {}).get("effects", ())
        }
    )
    return {
        "format": SCHEDULE_FORMAT,
        "graph": name,
        "order": order,
        "waves": parallel_waves(order, deps),
        "dependencies": topo["dependencies"],
        "dependents": topo["dependents"],
        "urgent": topo["urgent"],
        "effects": effects,
        "effect_violations": violations,
    }


def assert_effect_ordering(plan: dict[str, Any]) -> dict[str, Any]:
    """Fail closed when a schedule plan contains effect-ordering violations."""
    violations = plan.get("effect_violations")
    if not isinstance(violations, list) or not violations:
        return plan
    first = violations[0] if isinstance(violations[0], dict) else {"message": str(violations[0])}
    graph = plan.get("graph", "<unknown>")
    message = first.get("message") or "conflicting effects without an explicit ordering dependency"
    raise NovaError(
        f"Graph {graph}: {message}.",
        code=ErrorCode.INVALID_INPUT,
        category=ErrorCategory.VALIDATION,
        payload={"graph": graph, "violations": violations},
    )


def schedule_module(
    module: dict[str, Any],
    *,
    op_effects: Mapping[str, Mapping[str, Any]] | None = None,
) -> dict[str, Any]:
    """Schedule every graph in a NOVA module and fail closed on effect conflicts."""
    if not isinstance(module, dict):
        raise NovaError(
            "Module must be an object.",
            code=ErrorCode.INVALID_INPUT,
            category=ErrorCategory.VALIDATION,
        )
    graphs = module.get("graphs")
    if not isinstance(graphs, list):
        raise NovaError(
            "Module graphs must be a list.",
            code=ErrorCode.INVALID_INPUT,
            category=ErrorCategory.VALIDATION,
        )
    plans: list[dict[str, Any]] = []
    seen: set[str] = set()
    for graph in graphs:
        if not isinstance(graph, dict):
            raise NovaError("Each graph must be an object.", code=ErrorCode.INVALID_INPUT, category=ErrorCategory.VALIDATION)
        name = graph.get("name")
        if not isinstance(name, str) or not name.strip():
            raise NovaError("Each graph needs a non-empty name.", code=ErrorCode.INVALID_INPUT, category=ErrorCategory.VALIDATION)
        if name in seen:
            raise NovaError(f"Duplicate graph name: {name}.", code=ErrorCode.INVALID_INPUT, category=ErrorCategory.VALIDATION)
        seen.add(name)
        nodes = graph.get("nodes", [])
        required_roots = graph.get("requires")
        roots = required_roots if isinstance(required_roots, list) else None
        plan = schedule_graph(name, nodes, op_effects=op_effects, required_roots=roots)
        assert_effect_ordering(plan)
        plans.append(plan)
    return {"format": SCHEDULE_FORMAT, "graphs": plans}
