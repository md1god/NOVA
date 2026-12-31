"""Deterministic parallel execution and race detection for scheduled NOVA graphs (U13-3).

This module executes dependency-safe scheduler waves with bounded CPU-thread
parallelism for independent nodes, while keeping result collection and error
selection deterministic.

Race detection is fail-closed for the graph-level races that the NOVA Core
model can express:
- same-effect conflicts without an explicit dependency chain (from scheduler);
- duplicate node ids / duplicate output-slot writers inside a graph plan;
- conflicting writes observed to the same result slot at runtime.

Limitations (honest): this is a host-side Python executor. Python threads are
subject to the GIL for pure-Python bytecode, so CPU throughput gains are only
real when node evaluation releases the GIL (native extensions) or when used as
an execution model/oracle. It is not a proof of absence of races inside opaque
native node evaluators.
"""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Any, Callable, Mapping

from .errors import ErrorCategory, ErrorCode, NovaError
from .scheduler import schedule_graph

PARALLEL_FORMAT = "nova.parallel/0.1"
DEFAULT_MAX_WORKERS = 8
MAX_WORKERS = 64


def _fail(message: str, *, code: str = ErrorCode.INVALID_INPUT, payload: dict | None = None) -> NovaError:
    return NovaError(message, code=code, category=ErrorCategory.VALIDATION, payload=payload)


def _normalize_max_workers(max_workers: int | None) -> int:
    if max_workers is None:
        return DEFAULT_MAX_WORKERS
    if not isinstance(max_workers, int) or isinstance(max_workers, bool) or not 1 <= max_workers <= MAX_WORKERS:
        raise _fail(f"max_workers must be an integer in 1..{MAX_WORKERS}")
    return max_workers


def _node_map(plan: Mapping[str, Any]) -> dict[str, dict[str, Any]]:
    nodes = plan.get("nodes")
    if not isinstance(nodes, list):
        raise _fail("plan.nodes must be a list")
    out: dict[str, dict[str, Any]] = {}
    for node in nodes:
        if not isinstance(node, dict):
            raise _fail("each node must be an object")
        node_id = node.get("id")
        if not isinstance(node_id, str) or not node_id:
            raise _fail("every node needs a non-empty id")
        if node_id in out:
            raise _fail(f"duplicate node id {node_id!r}", payload={"node": node_id})
        out[node_id] = node
    return out


def detect_data_races(plan: Mapping[str, Any]) -> list[dict[str, Any]]:
    """Detect graph-level races/conflicts visible from a scheduler plan."""
    if not isinstance(plan, Mapping):
        raise _fail("plan must be an object")
    races: list[dict[str, Any]] = []
    for violation in plan.get("effect_violations") or []:
        if isinstance(violation, Mapping):
            races.append({
                "kind": "effect_order",
                "effect": violation.get("effect"),
                "first": violation.get("first"),
                "second": violation.get("second"),
                "message": violation.get("message") or "conflicting effects without ordering dependency",
            })
    # output slot collisions
    nodes = plan.get("nodes")
    if isinstance(nodes, list):
        seen_node: set[str] = set()
        writers: dict[str, str] = {}
        for node in nodes:
            if not isinstance(node, dict):
                continue
            node_id = node.get("id")
            if isinstance(node_id, str):
                if node_id in seen_node:
                    races.append({"kind": "duplicate_node", "node": node_id, "message": f"duplicate node id {node_id!r}"})
                seen_node.add(node_id)
            outputs = node.get("outputs")
            if isinstance(outputs, dict) and isinstance(node_id, str):
                for port in outputs.keys():
                    slot = f"{node_id}.{port}"
                    prev = writers.get(slot)
                    if prev is not None and prev != node_id:
                        races.append({"kind": "output_collision", "slot": slot, "first": prev, "second": node_id, "message": f"duplicate writer for output slot {slot}"})
                    writers[slot] = node_id
    # wave sanity: node in multiple waves
    seen_wave: set[str] = set()
    for wave in plan.get("waves") or []:
        if not isinstance(wave, list):
            continue
        for node_id in wave:
            if not isinstance(node_id, str):
                continue
            if node_id in seen_wave:
                races.append({"kind": "duplicate_schedule", "node": node_id, "message": f"node {node_id!r} appears in multiple waves"})
            seen_wave.add(node_id)
    return races


def assert_race_free(plan: Mapping[str, Any]) -> list[dict[str, Any]]:
    races = detect_data_races(plan)
    if races:
        first = races[0]
        raise NovaError(
            f"Data race/conflict detected: {first.get('message')}",
            code=ErrorCode.INVALID_INPUT,
            category=ErrorCategory.VALIDATION,
            payload={"races": races, "graph": plan.get("graph")},
        )
    return races


def execute_parallel(
    plan: Mapping[str, Any],
    run_node: Callable[[str, dict[str, Any], Mapping[str, Any]], Any],
    *,
    max_workers: int | None = None,
) -> dict[str, Any]:
    """Execute a scheduler plan wave-by-wave with parallelism inside each wave.

    ``run_node(node_id, node, results)`` is called for every node. It must be
    thread-safe for nodes scheduled in the same wave and must not mutate shared
    graph state. Results are collected deterministically by node id.
    """
    if not isinstance(plan, Mapping):
        raise _fail("plan must be an object")
    if not callable(run_node):
        raise _fail("run_node must be callable")
    workers = _normalize_max_workers(max_workers)
    assert_race_free(plan)

    by_id = _node_map(plan)
    waves = plan.get("waves")
    if not isinstance(waves, list):
        raise _fail("plan.waves must be a list")
    order = plan.get("order")
    if not isinstance(order, list):
        raise _fail("plan.order must be a list")

    scheduled = [node_id for wave in waves if isinstance(wave, list) for node_id in wave if isinstance(node_id, str)]
    if sorted(scheduled) != sorted([n for n in order if isinstance(n, str)]):
        raise _fail("plan.waves must cover the same nodes as plan.order")
    if len(scheduled) != len(set(scheduled)):
        raise _fail("plan.waves contains duplicate node ids")

    results: dict[str, Any] = {}
    wave_reports: list[dict[str, Any]] = []
    for index, wave in enumerate(waves):
        if not isinstance(wave, list) or not all(isinstance(n, str) for n in wave):
            raise _fail("each wave must be a list of node ids")
        missing = [node_id for node_id in wave if node_id not in by_id]
        if missing:
            raise _fail(f"wave references unknown node(s): {missing[:3]!r}")
        wave_report: dict[str, Any] = {"index": index, "nodes": list(wave), "parallel": len(wave) > 1}
        if len(wave) <= 1:
            for node_id in wave:
                if node_id in results:
                    raise NovaError(
                        f"Data race/conflict detected: duplicate runtime result for node {node_id!r}",
                        code=ErrorCode.INVALID_INPUT,
                        category=ErrorCategory.VALIDATION,
                        payload={"kind": "runtime_output_collision", "node": node_id, "graph": plan.get("graph")},
                    )
                results[node_id] = run_node(node_id, by_id[node_id], results)
            wave_reports.append(wave_report)
            continue

        errors: list[tuple[str, BaseException]] = []
        wave_results: dict[str, Any] = {}
        with ThreadPoolExecutor(max_workers=min(workers, len(wave))) as pool:
            futures = {pool.submit(run_node, node_id, by_id[node_id], dict(results)): node_id for node_id in wave}
            for fut in as_completed(futures):
                node_id = futures[fut]
                try:
                    wave_results[node_id] = fut.result()
                except BaseException as exc:  # noqa: BLE001
                    errors.append((node_id, exc))
        if errors:
            # deterministic error selection: first by wave node order
            order_index = {node_id: i for i, node_id in enumerate(wave)}
            errors.sort(key=lambda item: order_index.get(item[0], 10**9))
            node_id, exc = errors[0]
            if isinstance(exc, NovaError):
                raise exc
            raise NovaError(
                f"Parallel node execution failed for {node_id!r}: {exc}",
                code=ErrorCode.INVALID_INPUT,
                category=ErrorCategory.EXECUTION,
                payload={"node": node_id, "graph": plan.get("graph")},
            ) from exc
        # detect runtime output-slot collision (same key written by different nodes)
        for node_id in wave:
            if node_id in results:
                raise NovaError(
                    f"Data race/conflict detected: duplicate runtime result for node {node_id!r}",
                    code=ErrorCode.INVALID_INPUT,
                    category=ErrorCategory.VALIDATION,
                    payload={"kind": "runtime_output_collision", "node": node_id, "graph": plan.get("graph")},
                )
        for node_id in wave:
            results[node_id] = wave_results[node_id]
        wave_reports.append(wave_report)

    return {
        "format": PARALLEL_FORMAT,
        "graph": plan.get("graph"),
        "order": [n for n in order if isinstance(n, str)],
        "waves": [list(w) for w in waves if isinstance(w, list)],
        "max_workers": workers,
        "results": results,
        "wave_reports": wave_reports,
    }


def execute_graph_parallel(
    name: str,
    nodes: list[dict[str, Any]],
    run_node: Callable[[str, dict[str, Any], Mapping[str, Any]], Any],
    *,
    op_effects: Mapping[str, Mapping[str, Any]] | None = None,
    required_roots: list[str] | tuple[str, ...] | None = None,
    max_workers: int | None = None,
) -> dict[str, Any]:
    """Schedule a graph then execute it with parallel wave execution."""
    plan = schedule_graph(name, nodes, op_effects=op_effects, required_roots=required_roots)
    # include nodes so execute_parallel can validate identity and detect collisions
    plan = {**plan, "nodes": list(nodes)}
    return execute_parallel(plan, run_node, max_workers=max_workers)
