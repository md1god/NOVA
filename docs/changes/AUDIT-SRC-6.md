# AUDIT-SRC-6

## Acceptance criteria
- [x] 8 test files audited with compile/execution evidence.
- [x] `python3 -m py_compile` passes for all 8.
- [x] Targeted unittest batch passes.
- [x] `docs/audit/LEDGER.tsv` updated.

## Evidence
- Files: `tests/test_stats_median_bootstrap.py` (328), `tests/test_units.py` (323), `tests/test_browser_python_whitespace_parity.py` (308), `tests/test_stats_chi_square.py` (303), `tests/test_roadmap_task_graph.py` (294), `tests/test_dependabot_hygiene.py` (271), `tests/test_archive_bridge.py` (267), `tests/test_f64_oracle.py` (263) = 2357 lines.
- `py_compile` OK.
- `PYTHONPATH=src:tests python3 -m unittest ...` => `Ran 109 tests in 3.342s`, `OK (skipped=2)`.

STATUS: complete
