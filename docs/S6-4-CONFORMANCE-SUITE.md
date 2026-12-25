# S6-4 Conformance Suite Hardening

## Purpose

Strengthen the platform conformance workflow without changing conformance
semantics or weakening existing tests.

This slice adds a deterministic manifest and a small reporting/matrix runner on
top of the existing `nova.conformance` fixtures and APIs.

## Scope

Owned by this slice:

- `scripts/conformance_suite.py`
- `tests/test_conformance_suite.py`
- `docs/S6-4-CONFORMANCE-SUITE.md`

Not changed:

- `src/nova/*` (conformance semantics remain in `nova.conformance`)
- existing conformance fixtures
- existing conformance tests

## What it adds

### 1. Deterministic manifest

`manifest` emits a stable JSON manifest of the conformance corpus:

- cases sorted by `(kind, name)`
- stable fields (`name`, `kind`, `path`, `expected_keys`, `expect_error`)
- relative POSIX-style fixture paths
- explicit total/kind counts

This gives a machine-readable inventory that can be diffed across runs.

### 2. Clear pass/unsupported/fail reporting

`run` executes one backend and reports:

- `total`
- `passed`
- `unsupported` (backend reported `NovaError.unsupported_by_backend`; not a pass)
- `failed`

Human output prints a summary line; JSON output includes full per-case records
and counts.

### 3. Backend matrix command

`matrix` runs the same fixture corpus across selected backends and emits a
per-backend summary with the same counts.

Default matrix backends: `interpreter,python,wasm`.

Unavailable backends (for example `wasm` when Node.js is missing) are reported
explicitly. By default, case failures fail the command; unavailable backends are
reported but do not fail unless `--require-all` is set.

## Commands

From the repo root:

```powershell
# Deterministic manifest (JSON)
py -3 scripts/conformance_suite.py manifest --root conformance

# Single-backend run (human summary)
py -3 scripts/conformance_suite.py run --backend interpreter --root conformance

# Single-backend JSON report
py -3 scripts/conformance_suite.py run --backend python --root conformance --json

# Backend matrix (human summary)
py -3 scripts/conformance_suite.py matrix --backends interpreter,python,wasm --root conformance

# Backend matrix JSON report
py -3 scripts/conformance_suite.py matrix --backends interpreter,python --root conformance --json
```

Exit codes:

- `0`: success
- `1`: one or more conformance case failures (or unavailable backends with
  `--require-all`)
- `2`: usage/input/backend-availability error for single-backend `run`

## Report schemas

The script emits versioned JSON payloads:

- Manifest: `nova.conformance-manifest/0.1`
- Run/matrix report: `nova.conformance-report/0.1`

The report schema is intentionally small and deterministic so it can be used by
local checks or future CI/report consumers.

## Evidence (local)

Run the owned tests:

```powershell
py -3 -m unittest tests.test_conformance tests.test_conformance_agreement tests.test_conformance_suite -v
```

The existing conformance tests remain the semantic source of truth; the S6-4
tests verify manifest/report/matrix behavior.
