# S4-1 No-GIL / Free-Threaded Compatibility Validation (safe slice)

**Status:** PARTIAL / BLOCKED for actual free-threaded execution (no local no-GIL runtime).  
**Date:** 2026-12-25  
**Scope:** safe local validation only. No source/runtime behavior changes. No claim of full no-GIL support.

## Goal

Provide a small, evidence-backed compatibility slice for free-threaded/no-GIL readiness:

- record the local Python runtime/GIL configuration;
- run safe deterministic smoke checks that are meaningful for no-GIL readiness (pure functions, no shared mutable global state expected);
- document the exact blocker preventing real no-GIL execution validation in this environment.

## Environment evidence

Command evidence (local):

```text
py -3 -VV
Python 3.13.7 (tags/v3.13.7:bcee1c3, Aug 14 2025, 14:15:11) [MSC v.1944 64 bit (AMD64)]

py -0p
 -V:3.13 *        C:\Users\DiDo\AppData\Local\Programs\Python\Python313\python.exe
```

Runtime probe (`sys`, `sysconfig`):

```json
{
  "version": "3.13.7 (tags/v3.13.7:bcee1c3, Aug 14 2025, 14:15:11) [MSC v.1944 64 bit (AMD64)]",
  "version_info": [3, 13, 7, "final", 0],
  "implementation": "cpython",
  "py_gil_disabled_config": 0,
  "gil_enabled": true,
  "executable": "C:\\Users\\DiDo\\AppData\\Local\\Programs\\Python\\Python313\\python.exe",
  "platform": "win32"
}
```

## What was validated (safe, GIL-enabled)

Added `tests/test_nogil_compat.py` (stdlib `unittest`; does **not** assume a free-threaded build):

1. **GIL probe is non-fatal/informational**  
   - If `sys._is_gil_enabled()` exists, assert it returns a bool (no assumption that it is `False`).
2. **Pure numeric determinism under threads**  
   - Runs `nova.numeric.mean`, `var_sample`, `corr_pearson` concurrently (threads) on the same inputs; all results must match exactly.
3. **OBS archive reader determinism under threads**  
   - Runs `nova.obs.read_archive` concurrently on the same valid archive bytes; all parsed results must be identical.
4. **Pure graph validate/execute determinism under threads**  
   - Runs `nova.core.validate_module` + `execute_module` concurrently on the same small pure graph; all outputs must be identical (`{"sum": 42}`).

Command/result:

```text
cd /d C:\Users\DiDo\nova-agent-s4-nogil && set PYTHONPATH=src && py -3 -m unittest tests.test_nogil_compat -v
Ran 4 tests in 0.169s
OK
```

## What this means

- The exercised pure paths showed no nondeterminism or shared-state failure in threaded smoke runs under a normal GIL build.
- This is **not** proof of free-threaded/no-GIL correctness. The GIL can mask data races.

## Blocker (precise)

**BLOCKED (partial) for real no-GIL validation:** no free-threaded CPython runtime is available locally.

- Only CPython 3.13.7 is installed (`py -0p` shows one interpreter).
- `Py_GIL_DISABLED` config is `0`.
- `sys._is_gil_enabled()` is `True`.
- No `python3.13t`/free-threaded binary was found in this environment.

To complete actual no-GIL execution validation, rerun the same smoke test (and relevant determinism/conformance suites) on a free-threaded CPython build (`Py_GIL_DISABLED=1`, GIL disabled) and record results separately.

## Ownership / constraints

- New files only: `docs/S4-1-NOGIL-VALIDATION.md`, `tests/test_nogil_compat.py`.
- No edits to shared roadmap/progress/README/core/backend files.
- No merge. Suggested roadmap/log update belongs in PR description only.
