# AUDIT-SRC-8

## Acceptance criteria
- [x] 8 files audited (1 script + 7 tests) with compile/execution evidence.
- [x] `python3 -m py_compile` passes for all 8.
- [x] Targeted unittest batch passes.
- [x] `docs/audit/LEDGER.tsv` updated.

## Evidence
- Files: `tests/test_loops.py` (209), `tests/test_browser_contradictions.py` (205), `tests/test_lifetime.py` (204), `scripts/perf_baseline.py` (197), `tests/test_matrix_runtime.py` (197), `tests/test_pybackend.py` (190), `tests/test_budget.py` (188), `tests/test_stats_fisher_exact.py` (188) = 1578 lines.
- `py_compile` OK.
- `PYTHONPATH=src:tests python3 -m unittest ...` => `Ran 67 tests in 78.496s`, `OK (skipped=1)`.

STATUS: complete
