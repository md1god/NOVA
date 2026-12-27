"""Report declared contracts and statically prove a restricted subset of them.

Usage: python -m nova.contracts FILE [FILE ...]

``contract_report`` lists every graph's ``requires``/``ensures`` declarations so a
missing or empty contract is visible. It also runs a small, sound static analysis over
a documented restricted subset: pure scalar ``bool``/``i32`` graphs, with preconditions
that compare one input directly to a constant (optionally combined with ``and``,
``or`` and ``not``). A postcondition is reported ``proven`` only when the abstract
analysis establishes it for every input satisfying the preconditions. Everything
outside the subset is reported ``unproved``, never guessed. This is not a general
theorem prover and does not replace run-time contract checks.
"""
from __future__ import annotations

from typing import Any

from .core import NovaError, load_module, validate_module, wrap_i32

I32_MIN = -(2**31)
I32_MAX = 2**31 - 1
_TRUE = frozenset({True})
_FALSE = frozenset({False})
_BOTH = frozenset({True, False})
_FLIP = {"gt": "lt", "ge": "le", "lt": "gt", "le": "ge", "eq": "eq", "ne": "ne"}
_NEGATE = {"gt": "le", "ge": "lt", "lt": "ge", "le": "gt", "eq": "ne", "ne": "eq"}


def _producer(ref: str) -> str:
    return ref.split(".", 1)[0]


def _is_int(value: Any) -> bool:
    return isinstance(value, tuple) and len(value) == 2


def _is_bool(value: Any) -> bool:
    return isinstance(value, frozenset)


def _join(left: Any, right: Any) -> Any:
    if left is None or right is None:
        return None
    if _is_bool(left) and _is_bool(right):
        return left | right
    if _is_int(left) and _is_int(right):
        return (min(left[0], right[0]), max(left[1], right[1]))
    return None


def _add(left: tuple[int, int], right: tuple[int, int]) -> tuple[int, int] | None:
    low, high = left[0] + right[0], left[1] + right[1]
    return (low, high) if I32_MIN <= low and high <= I32_MAX else None


def _sub(left: tuple[int, int], right: tuple[int, int]) -> tuple[int, int] | None:
    low, high = left[0] - right[1], left[1] - right[0]
    return (low, high) if I32_MIN <= low and high <= I32_MAX else None


def _mul(left: tuple[int, int], right: tuple[int, int]) -> tuple[int, int] | None:
    products = (left[0] * right[0], left[0] * right[1],
                left[1] * right[0], left[1] * right[1])
    low, high = min(products), max(products)
    return (low, high) if I32_MIN <= low and high <= I32_MAX else None


def _compare(op: str, left: tuple[int, int], right: tuple[int, int]) -> frozenset[bool]:
    if op == "eq":
        if left[1] < right[0] or right[1] < left[0]:
            return _FALSE
        if left == right and left[0] == left[1]:
            return _TRUE
        return _BOTH
    if op == "ne":
        return frozenset(not value for value in _compare("eq", left, right))
    if op == "lt":
        if left[1] < right[0]:
            return _TRUE
        if left[0] >= right[1]:
            return _FALSE
        return _BOTH
    if op == "le":
        if left[1] <= right[0]:
            return _TRUE
        if left[0] > right[1]:
            return _FALSE
        return _BOTH
    if op == "gt":
        if left[0] > right[1]:
            return _TRUE
        if left[1] <= right[0]:
            return _FALSE
        return _BOTH
    if op == "ge":
        if left[0] >= right[1]:
            return _TRUE
        if left[1] < right[0]:
            return _FALSE
        return _BOTH
    return _BOTH


def _apply_constraint(bounds: dict[str, list[int]], input_id: str, op: str, value: int) -> None:
    low, high = bounds[input_id]
    if op == "gt":
        low = max(low, value + 1)
    elif op == "ge":
        low = max(low, value)
    elif op == "lt":
        high = min(high, value - 1)
    elif op == "le":
        high = min(high, value)
    elif op == "eq":
        low, high = max(low, value), min(high, value)
    bounds[input_id] = [low, high]


def _extract_constraints(node_id: str, polarity: bool, nodes: dict[str, dict[str, Any]],
                         bounds: dict[str, list[int]],
                         visited: set[tuple[str, bool]] | None = None) -> None:
    """Derive sound i32 bounds with an iterative, polarity-aware DAG walk.

    The graph validator has already enforced acyclicity and node-count limits.
    A visited set prevents repeated expansion of shared boolean subgraphs.
    """
    pending = [(node_id, polarity)]
    if visited is None:
        visited = set()
    relations = {"core.i32.gt": "gt", "core.i32.ge": "ge", "core.i32.lt": "lt",
                 "core.i32.le": "le", "core.i32.eq": "eq", "core.i32.ne": "ne"}
    while pending:
        current_id, current_polarity = pending.pop()
        state = (current_id, current_polarity)
        if state in visited:
            continue
        visited.add(state)
        node = nodes[current_id]
        op = node["op"]
        inputs = node.get("inputs", {})
        if op == "core.bool.not":
            pending.append((_producer(inputs["value"]), not current_polarity))
            continue
        if op == "core.bool.and" and current_polarity:
            pending.append((_producer(inputs["left"]), True))
            pending.append((_producer(inputs["right"]), True))
            continue
        if op == "core.bool.or" and not current_polarity:
            pending.append((_producer(inputs["left"]), False))
            pending.append((_producer(inputs["right"]), False))
            continue
        relation = relations.get(op)
        if relation is None:
            continue
        left_id, right_id = _producer(inputs["left"]), _producer(inputs["right"])
        left, right = nodes[left_id], nodes[right_id]
        if (left["op"] == "core.input" and left_id in bounds
                and left["outputs"]["value"] == "i32"
                and right["op"] == "core.const" and right["outputs"]["value"] == "i32"):
            input_id, constant, relation_op = left_id, right.get("attributes", {}).get("value"), relation
        elif (right["op"] == "core.input" and right_id in bounds
                and right["outputs"]["value"] == "i32"
                and left["op"] == "core.const" and left["outputs"]["value"] == "i32"):
            input_id, constant, relation_op = right_id, left.get("attributes", {}).get("value"), _FLIP[relation]
        else:
            continue
        if type(constant) is not int:
            continue
        if not current_polarity:
            relation_op = _NEGATE[relation_op]
        _apply_constraint(bounds, input_id, relation_op, constant)


def _eval_node(node: dict[str, Any], nodes: dict[str, dict[str, Any]], env: dict[str, Any],
               bounds: dict[str, list[int]]) -> Any:
    op = node["op"]
    if op == "core.input":
        value_type = node["outputs"]["value"]
        if value_type == "i32":
            low, high = bounds[node["id"]]
            return (low, high)
        return _BOTH if value_type == "bool" else None
    if op == "core.const":
        value = node.get("attributes", {}).get("value")
        if type(value) is bool:
            return _TRUE if value else _FALSE
        if type(value) is int and I32_MIN <= value <= I32_MAX:
            return (value, value)
        return None
    inputs = node.get("inputs", {})

    def arg(name: str) -> Any:
        return env.get(_producer(inputs[name]))

    if op in {"core.i32.add.checked", "core.i32.sub.checked", "core.i32.mul.checked"}:
        left, right = arg("left"), arg("right")
        if not (_is_int(left) and _is_int(right)):
            return None
        if op == "core.i32.add.checked":
            return _add(left, right)
        if op == "core.i32.sub.checked":
            return _sub(left, right)
        return _mul(left, right)
    if op in {"core.i32.add.wrapping", "core.i32.sub.wrapping", "core.i32.mul.wrapping"}:
        left, right = arg("left"), arg("right")
        if not (_is_int(left) and _is_int(right)) or left[0] != left[1] or right[0] != right[1]:
            return None
        if op == "core.i32.add.wrapping":
            return (wrap_i32(left[0] + right[0]),) * 2
        if op == "core.i32.sub.wrapping":
            return (wrap_i32(left[0] - right[0]),) * 2
        return (wrap_i32(left[0] * right[0]),) * 2
    if op in {"core.i32.div.checked", "core.i32.rem.checked"}:
        left, right = arg("left"), arg("right")
        if not (_is_int(left) and _is_int(right)) or left[0] != left[1] or right[0] != right[1]:
            return None
        if right[0] == 0:
            return None
        quotient = abs(left[0]) // abs(right[0])
        if (left[0] < 0) != (right[0] < 0):
            quotient = -quotient
        if op == "core.i32.div.checked":
            if not I32_MIN <= quotient <= I32_MAX:
                return None
            return (quotient, quotient)
        remainder = left[0] - quotient * right[0]
        return (remainder, remainder)
    compare_ops = {"core.i32.eq": "eq", "core.i32.ne": "ne", "core.i32.lt": "lt",
                   "core.i32.le": "le", "core.i32.gt": "gt", "core.i32.ge": "ge"}
    if op in compare_ops:
        left_ref, right_ref = inputs["left"], inputs["right"]
        if _producer(left_ref) == _producer(right_ref):
            relation = compare_ops[op]
            return _TRUE if relation in {"eq", "le", "ge"} else _FALSE
        left, right = arg("left"), arg("right")
        if not (_is_int(left) and _is_int(right)):
            return None
        return _compare(compare_ops[op], left, right)
    if op == "core.bool.and":
        left, right = arg("left"), arg("right")
        if not (_is_bool(left) and _is_bool(right)):
            if left == _FALSE or right == _FALSE:
                return _FALSE
            return None
        return frozenset(a and b for a in left for b in right)
    if op == "core.bool.or":
        left, right = arg("left"), arg("right")
        if not (_is_bool(left) and _is_bool(right)):
            if left == _TRUE or right == _TRUE:
                return _TRUE
            return None
        return frozenset(a or b for a in left for b in right)
    if op == "core.bool.not":
        value = arg("value")
        return frozenset(not item for item in value) if _is_bool(value) else None
    if op == "core.bool.select":
        condition, if_true, if_false = arg("condition"), arg("if_true"), arg("if_false")
        if condition == _TRUE:
            return if_true
        if condition == _FALSE:
            return if_false
        if condition == _BOTH:
            return _join(if_true, if_false)
        return None
    if op == "core.bool.assert":
        return _TRUE  # A completed execution has a true condition and returns true.
    return None


def _prove_graph(graph: dict[str, Any], order: list[str],
                 input_types: dict[str, str]) -> dict[str, Any]:
    nodes = {node["id"]: node for node in graph["nodes"]}
    bounds: dict[str, list[int]] = {
        node_id: [I32_MIN, I32_MAX] for node_id, value_type in input_types.items()
        if value_type == "i32"
    }
    requires = list(graph.get("requires", []))
    # Preconditions share one proof context: common DAG nodes constrain the same
    # input domain, so applying a (node, polarity) state once is sufficient.
    visited_constraints: set[tuple[str, bool]] = set()
    for node_id in requires:
        _extract_constraints(node_id, True, nodes, bounds, visited_constraints)
    impossible_bounds = any(low > high for low, high in bounds.values())
    env: dict[str, Any] = {}
    for node_id in order:
        env[node_id] = _eval_node(nodes[node_id], nodes, env, bounds)

    requires_status = {}
    contradiction = impossible_bounds
    for node_id in requires:
        value = env.get(node_id)
        if value == _FALSE:
            requires_status[node_id] = "contradiction"
            contradiction = True
        elif value == _TRUE:
            requires_status[node_id] = "proven"
        else:
            requires_status[node_id] = "assumed"

    ensures = list(graph.get("ensures", []))
    ensures_status: dict[str, str] = {}
    if contradiction:
        for node_id in ensures:
            ensures_status[node_id] = "vacuous"
        proof_status = "vacuous" if ensures else "not-applicable"
    else:
        for node_id in ensures:
            value = env.get(node_id)
            if value == _TRUE:
                ensures_status[node_id] = "proven"
            elif value == _FALSE:
                ensures_status[node_id] = "disproven"
            else:
                ensures_status[node_id] = "unproved"
        if not ensures:
            proof_status = "not-applicable"
        elif all(value == "proven" for value in ensures_status.values()):
            proof_status = "proven"
        elif any(value == "disproven" for value in ensures_status.values()):
            proof_status = "disproven"
        else:
            proof_status = "unproved"
    return {
        "status": proof_status,
        "requires": requires_status,
        "ensures": ensures_status,
        "restricted_subset": "pure scalar bool/i32; direct input-vs-constant preconditions",
    }


def contract_report(module: dict[str, Any]) -> list[dict[str, Any]]:
    """One entry per graph: contracts, literal flags, and restricted static proof."""
    orders = validate_module(module)
    graphs = {graph["name"]: graph for graph in module["graphs"]}
    report = []
    for graph in module["graphs"]:
        ops = {node["id"]: node["op"] for node in graph["nodes"]}
        requires = list(graph.get("requires", []))
        ensures = list(graph.get("ensures", []))
        constant = [node_id for node_id in requires + ensures if ops[node_id] == "core.const"]
        if not ensures:
            status = "no-ensures"  # nothing is claimed about the result
        elif all(node_id in constant for node_id in ensures):
            status = "constant-ensures"  # every claim is a literal, so it checks nothing
        else:
            status = "has-ensures"
        input_types = {
            node["id"]: node["outputs"]["value"] for node in graph["nodes"]
            if node["op"] == "core.input"
        }
        proof = _prove_graph(graph, orders[graph["name"]], input_types)
        report.append({"graph": graph["name"], "requires": requires, "ensures": ensures,
                       "constant": constant, "status": status, "proof": proof})
    return report


def main(argv: list[str] | None = None) -> int:
    import sys
    from pathlib import Path

    paths = sys.argv[1:] if argv is None else argv
    if not paths:
        print("usage: python -m nova.contracts FILE [FILE ...]", file=sys.stderr)
        return 2
    code = 0
    for path in paths:
        try:
            entries = contract_report(load_module(Path(path)))
        except (NovaError, OSError) as exc:
            print(f"{path}: NOVA error: {exc}", file=sys.stderr)
            code = 2
            continue
        for entry in entries:
            print(f"{path}: {entry['graph']}: {entry['status']} "
                  f"proof={entry['proof']['status']} "
                  f"(requires={len(entry['requires'])}, ensures={len(entry['ensures'])}, "
                  f"constant={len(entry['constant'])})")
    return code


if __name__ == "__main__":
    raise SystemExit(main())
