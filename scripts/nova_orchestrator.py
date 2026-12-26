#!/usr/bin/env python3
"""Deterministic NOVA orchestrator task-registry tooling.

Reads a JSON task registry and provides:
- status: summary counts
- next: ready tasks with dependencies satisfied (resource-aware via --max-agents)
- validate: structural and ownership conflict checks

No network calls. No agent spawning. Deterministic output.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

REGISTRY_SCHEMA = "nova-orchestrator-task-registry/1"
MAX_REGISTRY_BYTES = 16 * 1024 * 1024
MAX_REGISTRY_TOKENS = 500_000
MAX_TASKS = 2048
MAX_TOTAL_PATHS = 2048
MAX_TOTAL_DEPENDENCIES = 8192
MAX_OWNERSHIP_CONFLICTS = 4096
ALLOWED_STATUSES = {"done", "partial", "blocked", "ready", "in_progress"}
REQUIRED_FIELDS = (
    "id",
    "title",
    "status",
    "owner",
    "depends_on",
    "paths",
    "blocked_reason",
    "evidence",
)


def _err(errors: list[dict[str, str]], code: str, message: str, task_id: str | None = None) -> None:
    item: dict[str, str] = {"code": code, "message": message}
    if task_id is not None:
        item["task_id"] = task_id
    errors.append(item)


def _unique_json_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate JSON object key {key!r}")
        result[key] = value
    return result


def _preflight_json_tokens(text: str) -> None:
    """Reject structurally large JSON before object construction."""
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

        if tokens > MAX_REGISTRY_TOKENS:
            raise ValueError(
                f"registry exceeds JSON token limit of {MAX_REGISTRY_TOKENS}"
            )

def load_registry(path: Path) -> dict[str, Any]:
    try:
        with path.open("rb") as handle:
            raw = handle.read(MAX_REGISTRY_BYTES + 1)
    except FileNotFoundError as exc:
        raise SystemExit(f"registry not found: {path}") from exc
    except OSError as exc:
        raise SystemExit(f"cannot read registry: {path}: {exc}") from exc
    if len(raw) > MAX_REGISTRY_BYTES:
        raise SystemExit(f"registry exceeds {MAX_REGISTRY_BYTES} bytes: {path}")
    try:
        text = raw.decode("utf-8")
        _preflight_json_tokens(text)
        data = json.loads(text, object_pairs_hook=_unique_json_object)
    except (UnicodeDecodeError, ValueError, RecursionError) as exc:
        raise SystemExit(f"invalid JSON in {path}: {exc}") from exc
    if not isinstance(data, dict):
        raise SystemExit("registry root must be a JSON object")
    return data


def _tasks(data: dict[str, Any]) -> tuple[list[dict[str, Any]], list[dict[str, str]]]:
    errors: list[dict[str, str]] = []
    tasks = data.get("tasks")
    if not isinstance(tasks, list):
        _err(errors, "bad_tasks", "top-level 'tasks' must be a list")
        return [], errors
    if len(tasks) > MAX_TASKS:
        _err(errors, "registry_limit",
             f"task count {len(tasks)} exceeds the limit of {MAX_TASKS}")
        return [], errors
    out: list[dict[str, Any]] = []
    for i, task in enumerate(tasks):
        if not isinstance(task, dict):
            _err(errors, "bad_task", f"tasks[{i}] must be an object")
            continue
        out.append(task)
    return out, errors


def _normalize_path(value: str, root: Path | None = None) -> str:
    """Return a canonical repo-relative path; reject absolute or root-escaping paths.

    Resolve the complete path before comparing ownership. Do not collapse parent
    directory components lexically before resolving symlinks: a symlink followed
    by a parent component can resolve somewhere different from its lexical form.
    """
    if not isinstance(value, str) or not value.strip():
        raise ValueError("path must be a non-empty string")
    p = value.strip().replace("\\", "/")
    if p.startswith("/") or (len(p) >= 2 and p[1] == ":" and p[0].isalpha()):
        raise ValueError("path must be repository-relative")
    repo_root = (root if root is not None else Path(__file__).resolve().parents[1]).resolve()
    candidate = repo_root.joinpath(p).resolve(strict=False)
    try:
        relative = candidate.relative_to(repo_root)
    except ValueError:
        raise ValueError("path resolves outside the repository root") from None
    return relative.as_posix() or "."


def _path_is_safe(value: Any, root: Path | None = None) -> bool:
    try:
        _normalize_path(value, root)
    except (OSError, RuntimeError, ValueError):
        return False
    return True


def _normalized_paths_overlap(a: str | None, b: str | None) -> bool:
    """Compare canonical paths; invalid declarations conservatively overlap everything."""
    if a is None or b is None:
        return True
    if a == "." or b == "." or a == b:
        return True
    # Boundary-aware prefix overlap in either direction.
    return b.startswith(a + "/") or a.startswith(b + "/")


def _paths_overlap(a: str, b: str, root: Path | None = None) -> bool:
    try:
        aa = _normalize_path(a, root)
        bb = _normalize_path(b, root)
    except (OSError, RuntimeError, ValueError):
        # Invalid ownership declarations fail closed instead of bypassing a conflict.
        return True
    return _normalized_paths_overlap(aa, bb)


def validate_registry(data: dict[str, Any]) -> list[dict[str, str]]:
    if not isinstance(data, dict):
        return [{"code": "bad_registry", "message": "registry root must be an object"}]
    errors: list[dict[str, str]] = []
    if data.get("schema") != REGISTRY_SCHEMA:
        _err(
            errors,
            "invalid_schema",
            f"registry schema must be {REGISTRY_SCHEMA!r}",
        )
    tasks, task_errors = _tasks(data)
    errors.extend(task_errors)
    if len(tasks) > MAX_TASKS:
        _err(errors, "registry_limit",
             f"task count {len(tasks)} exceeds the limit of {MAX_TASKS}")
        return errors

    total_paths = sum(
        len(task["paths"]) for task in tasks
        if isinstance(task.get("paths"), list)
    )
    if total_paths > MAX_TOTAL_PATHS:
        _err(errors, "registry_limit",
             f"owned path count {total_paths} exceeds the limit of {MAX_TOTAL_PATHS}")
        return errors

    total_dependencies = sum(
        len(task["depends_on"]) for task in tasks
        if isinstance(task.get("depends_on"), list)
    )
    if total_dependencies > MAX_TOTAL_DEPENDENCIES:
        _err(errors, "registry_limit",
             f"dependency count {total_dependencies} exceeds the limit of {MAX_TOTAL_DEPENDENCIES}")
        return errors

    normalized_path_cache: dict[str, str | None] = {}

    def canonical_path(value: str) -> str | None:
        if value not in normalized_path_cache:
            try:
                normalized_path_cache[value] = _normalize_path(value)
            except (OSError, RuntimeError, ValueError):
                normalized_path_cache[value] = None
        return normalized_path_cache[value]

    seen: dict[str, int] = {}

    for i, task in enumerate(tasks):
        # Required fields / types
        for field in REQUIRED_FIELDS:
            if field not in task:
                _err(errors, "missing_field", f"tasks[{i}] missing required field '{field}'")
        tid = task.get("id")
        if not isinstance(tid, str) or not tid.strip():
            _err(errors, "bad_id", f"tasks[{i}] has missing/invalid id")
            tid = None
        else:
            if tid in seen:
                _err(errors, "duplicate_id", f"duplicate task id '{tid}'", task_id=tid)
            else:
                seen[tid] = i

        status = task.get("status")
        if not isinstance(status, str) or status not in ALLOWED_STATUSES:
            _err(
                errors,
                "invalid_status",
                f"task has invalid status {status!r} (allowed: {sorted(ALLOWED_STATUSES)})",
                task_id=tid if isinstance(tid, str) else None,
            )

        for list_field in ("depends_on", "paths", "evidence"):
            if list_field not in task:
                continue  # missing_field was already recorded above
            value = task[list_field]
            if not isinstance(value, list) or not all(isinstance(x, str) for x in value):
                _err(
                    errors,
                    "bad_field_type",
                    f"'{list_field}' must be a list of strings",
                    task_id=tid if isinstance(tid, str) else None,
                )
                continue
            if list_field == "paths":
                for path in value:
                    if canonical_path(path) is None:
                        _err(
                            errors,
                            "invalid_path",
                            f"task path {path!r} must be repository-relative and remain inside the repository",
                            task_id=tid if isinstance(tid, str) else None,
                        )

        for str_field in ("title", "owner", "blocked_reason"):
            if str_field not in task:
                continue  # missing_field was already recorded above
            value = task[str_field]
            if not isinstance(value, str):
                _err(
                    errors,
                    "bad_field_type",
                    f"'{str_field}' must be a string",
                    task_id=tid if isinstance(tid, str) else None,
                )

        if status == "blocked":
            reason = task.get("blocked_reason")
            if not isinstance(reason, str) or not reason.strip():
                _err(errors, "blocked_missing_reason", "blocked task must have blocked_reason", task_id=tid if isinstance(tid, str) else None)

    # Missing deps (only when IDs are usable)
    known_ids = {t.get("id") for t in tasks if isinstance(t.get("id"), str) and t.get("id")}
    for task in tasks:
        tid = task.get("id") if isinstance(task.get("id"), str) else None
        deps = task.get("depends_on")
        if not isinstance(deps, list):
            continue
        for dep in deps:
            if not isinstance(dep, str):
                continue
            if dep not in known_ids:
                _err(errors, "missing_dep", f"depends_on references missing task '{dep}'", task_id=tid)

    # Reject self-dependencies and longer dependency cycles explicitly.
    dependency_map: dict[str, list[str]] = {}
    for task in tasks:
        tid = task.get("id")
        deps = task.get("depends_on")
        if isinstance(tid, str) and isinstance(deps, list):
            dependency_map[tid] = [dep for dep in deps if isinstance(dep, str) and dep in known_ids]

    state: dict[str, int] = {}  # 0/unseen, 1/active, 2/complete
    reported_cycles: set[tuple[str, ...]] = set()
    for root in sorted(dependency_map):
        if state.get(root, 0) != 0:
            continue
        stack: list[tuple[str, int]] = [(root, 0)]
        active_path: list[str] = []
        active_positions: dict[str, int] = {}
        while stack:
            current, next_index = stack[-1]
            if current not in active_positions:
                active_positions[current] = len(active_path)
                active_path.append(current)
                state[current] = 1
            dependencies = dependency_map.get(current, [])
            if next_index < len(dependencies):
                dependency = dependencies[next_index]
                stack[-1] = (current, next_index + 1)
                dependency_state = state.get(dependency, 0)
                if dependency_state == 0:
                    stack.append((dependency, 0))
                elif dependency_state == 1:
                    cycle = tuple(sorted(active_path[active_positions[dependency]:]))
                    if cycle not in reported_cycles:
                        reported_cycles.add(cycle)
                        _err(
                            errors,
                            "dependency_cycle",
                            "dependency cycle detected among tasks: " + ", ".join(cycle),
                            task_id=cycle[0],
                        )
            else:
                stack.pop()
                active_path.pop()
                active_positions.pop(current, None)
                state[current] = 2

    # Ownership conflicts among non-DONE tasks.
    active = []
    for task in tasks:
        tid = task.get("id")
        status = task.get("status")
        paths = task.get("paths")
        if not isinstance(tid, str) or status == "done":
            continue
        if not isinstance(paths, list) or not all(isinstance(p, str) for p in paths):
            continue
        # Store canonical forms once. Re-resolving symlinks inside the pairwise
        # comparison loop made a bounded registry needlessly expensive.
        active.append((tid, [(path, canonical_path(path)) for path in paths]))

    conflict_count = 0
    conflict_limit_reached = False
    for i in range(len(active)):
        if conflict_limit_reached:
            break
        tid_a, paths_a = active[i]
        for j in range(i + 1, len(active)):
            tid_b, paths_b = active[j]
            pair_conflict = False
            for pa, canonical_a in paths_a:
                for pb, canonical_b in paths_b:
                    if _normalized_paths_overlap(canonical_a, canonical_b):
                        _err(
                            errors,
                            "ownership_conflict",
                            f"non-done tasks '{tid_a}' and '{tid_b}' declare overlapping paths '{pa}' and '{pb}'",
                            task_id=tid_a,
                        )
                        conflict_count += 1
                        pair_conflict = True
                        if conflict_count >= MAX_OWNERSHIP_CONFLICTS:
                            _err(
                                errors,
                                "registry_limit",
                                f"ownership conflict reports reached the limit of {MAX_OWNERSHIP_CONFLICTS}",
                            )
                            conflict_limit_reached = True
                        break
                if pair_conflict:
                    break
            if conflict_limit_reached:
                break

    return errors


def compute_status(data: dict[str, Any]) -> dict[str, Any]:
    tasks, structural = _tasks(data)
    counts: dict[str, int] = {s: 0 for s in sorted(ALLOWED_STATUSES)}
    unknown = 0
    for task in tasks:
        status = task.get("status")
        if isinstance(status, str) and status in counts:
            counts[status] += 1
        else:
            unknown += 1
    return {
        "command": "status",
        "total": len(tasks),
        "counts": counts,
        "unknown_status": unknown,
        "structural_errors": structural,
    }


def compute_next(data: dict[str, Any], max_agents: int) -> dict[str, Any]:
    tasks, structural = _tasks(data)
    # Scheduling must fail closed on malformed registries. Ownership overlaps are
    # intentionally excluded here: the resource-aware selector below resolves
    # those conflicts by selecting only a non-overlapping subset.
    validation_errors = validate_registry(data)
    blocking_errors = [error for error in validation_errors if error["code"] != "ownership_conflict"]
    if blocking_errors:
        return {
            "command": "next",
            "max_agents": max_agents,
            "ready_count": 0,
            "selected_count": 0,
            "selected": [],
            "ready": [],
            "blocked_by_deps": [],
            "blocked_by_paths": [],
            "blocked_by_resources": [],
            "structural_errors": blocking_errors,
        }

    by_id: dict[str, dict[str, Any]] = {}
    for task in tasks:
        tid = task.get("id")
        if isinstance(tid, str):
            by_id[tid] = task

    ready: list[dict[str, Any]] = []
    blocked_by_deps: list[dict[str, Any]] = []
    blocked_by_paths: list[dict[str, Any]] = []
    for task in tasks:
        tid = task.get("id")
        status = task.get("status")
        deps = task.get("depends_on")
        if not isinstance(tid, str) or not isinstance(status, str):
            continue
        if status not in {"ready", "partial"}:
            continue
        if not isinstance(deps, list) or not all(isinstance(d, str) for d in deps):
            blocked_by_deps.append({"id": tid, "reason": "invalid depends_on"})
            continue
        missing = [d for d in deps if d not in by_id]
        unmet = [d for d in deps if d in by_id and by_id[d].get("status") != "done"]
        if missing or unmet:
            blocked_by_deps.append({"id": tid, "missing_deps": missing, "unmet_deps": unmet})
            continue
        paths = task.get("paths")
        if not isinstance(paths, list) or not all(isinstance(path, str) for path in paths):
            blocked_by_paths.append({"id": tid, "reason": "paths must be a list of strings"})
            continue
        invalid_paths = [path for path in paths if not _path_is_safe(path)]
        if invalid_paths:
            blocked_by_paths.append({"id": tid, "invalid_paths": invalid_paths})
            continue
        ready.append(
            {
                "id": tid,
                "title": task.get("title"),
                "status": status,
                "owner": task.get("owner"),
                "depends_on": deps,
                "paths": paths,
            }
        )

    # Deterministic order: no implicit priority; use lexical task ID order.
    ready.sort(key=lambda x: x["id"])
    selected: list[dict[str, Any]] = []
    blocked_by_resources: list[dict[str, Any]] = []
    reserved_paths = [
        (task.get("id"), path)
        for task in tasks
        if task.get("status") == "in_progress" and isinstance(task.get("id"), str)
        and isinstance(task.get("paths"), list)
        for path in task["paths"]
        if isinstance(path, str)
    ]
    selected_paths: list[tuple[str, str]] = []
    for task in ready:
        if len(selected) >= max_agents:
            break
        conflicts = [
            {"task_id": owner_id, "path": owner_path, "conflicting_path": path}
            for path in task["paths"]
            for owner_id, owner_path in [*reserved_paths, *selected_paths]
            if _paths_overlap(path, owner_path)
        ]
        if conflicts:
            blocked_by_resources.append({"id": task["id"], "conflicts_with": conflicts})
            continue
        selected.append(task)
        selected_paths.extend((task["id"], path) for path in task["paths"])
    return {
        "command": "next",
        "max_agents": max_agents,
        "ready_count": len(ready),
        "selected_count": len(selected),
        "selected": selected,
        "ready": ready,
        "blocked_by_deps": blocked_by_deps,
        "blocked_by_paths": blocked_by_paths,
        "blocked_by_resources": blocked_by_resources,
        "structural_errors": structural,
    }


def cmd_validate(data: dict[str, Any]) -> dict[str, Any]:
    errors = validate_registry(data)
    return {
        "command": "validate",
        "ok": len(errors) == 0,
        "error_count": len(errors),
        "errors": errors,
    }


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="nova_orchestrator.py", description="NOVA task registry orchestrator tooling")
    p.add_argument(
        "--registry",
        default="docs/orchestration/task-registry.json",
        help="Path to task registry JSON (default: docs/orchestration/task-registry.json)",
    )
    sub = p.add_subparsers(dest="command", required=True)

    sub.add_parser("status", help="Show task summary counts")
    next_p = sub.add_parser("next", help="Show ready tasks with dependencies satisfied")
    next_p.add_argument("--max-agents", type=int, default=1, help="Maximum number of tasks to select (default: 1)")
    sub.add_parser("validate", help="Validate registry structure, deps, and ownership conflicts")
    return p


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.command == "next" and args.max_agents < 0:
        print(json.dumps({"command": "next", "ok": False, "error": "--max-agents must be >= 0"}, indent=2), flush=True)
        return 2

    data = load_registry(Path(args.registry))

    if args.command == "status":
        result = compute_status(data)
        print(json.dumps(result, indent=2, ensure_ascii=False))
        return 0
    if args.command == "next":
        result = compute_next(data, args.max_agents)
        print(json.dumps(result, indent=2, ensure_ascii=False))
        return 0
    if args.command == "validate":
        result = cmd_validate(data)
        print(json.dumps(result, indent=2, ensure_ascii=False))
        return 0 if result["ok"] else 1

    parser.error(f"unknown command: {args.command}")
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
