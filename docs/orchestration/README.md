# NOVA orchestrator tooling (deterministic slice)

This directory contains a small, local-only orchestrator helper for NOVA task slices.
It is **not** an agent runner and makes **no** network/API calls.

## Files

- `docs/orchestration/task-registry.json` - factual task snapshot (status/owner/deps/paths/evidence), refreshed against `main` after PR #293; the full item-by-item roadmap reconciliation remains outstanding.
- `scripts/nova_orchestrator.py` - deterministic CLI for status, ready-task selection, and validation.
- `tests/test_nova_orchestrator.py` - unit tests for the CLI/validation rules.

## Task registry schema

Top-level JSON object:

- `schema` (string)
- `updated_at` (string, YYYY-MM-DD)
- `source` (object, optional metadata)
- `tasks` (array)

Each task object:

- `id` (string, unique)
- `title` (string)
- `status` (`done` | `partial` | `blocked` | `ready` | `in_progress`)
- `owner` (string)
- `depends_on` (array of task IDs)
- `paths` (array of repo path prefixes owned by the task)
- `blocked_reason` (string; required to be non-empty when `status` is `blocked`)
- `evidence` (array of strings: PRs/commits/docs/tests)

## Commands

Run from the repository root:

```powershell
python scripts/nova_orchestrator.py --registry docs/orchestration/task-registry.json status
python scripts/nova_orchestrator.py --registry docs/orchestration/task-registry.json next --max-agents 2
python scripts/nova_orchestrator.py --registry docs/orchestration/task-registry.json validate
```

### `status`

Prints JSON summary counts (`done`, `partial`, `blocked`, `ready`, `in_progress`, total).

### `next`

Selects tasks that are eligible to pick up now:

- status is `ready` or `partial` (an `in_progress` task is treated as an existing path reservation, not reassigned)
- every `depends_on` ID exists and is `done`

The command is resource-aware: `--max-agents N` returns at most `N` selected tasks.
Selection is deterministic (lexical task ID order after eligibility filtering). Paths owned by
existing `in_progress` tasks are reserved, and selected tasks never overlap each other.
Conflicting candidates remain visible in `ready` and are listed under `blocked_by_resources`
with the conflicting active/selected task and path.

### `validate`

Checks:

- registry shape and required fields
- allowed status values
- duplicate task IDs
- missing dependencies
- blocked tasks missing `blocked_reason`
- file-ownership conflicts among non-`done` tasks

Ownership conflict rule: two non-`done` tasks conflict when any declared path prefixes overlap
(same path, or one is a path-prefix parent of the other). This is a coordination guardrail;
assign primary owned paths/prefixes, not every file a task might touch.

Exit code is `0` when valid, `1` when validation errors are found.

## Scope / limits

- Deterministic local tooling only.
- Does not edit ledgers, spawn agents, or claim work is complete.
- The included registry is a snapshot; update it with evidence when task state changes.
