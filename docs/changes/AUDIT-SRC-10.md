# AUDIT-SRC-10

## Acceptance criteria
- [x] 17 files audited (15 Python test modules, 1 JSON fixture, 1 JS oracle harness).
- [x] `python3 -m py_compile` passes for all 15 Python files.
- [x] Targeted Python unittest batches pass; JSON parses; JS oracle harness passes.
- [x] `docs/audit/LEDGER.tsv` updated.

## Evidence
- Files: `tests/test_limits.py` (118), `tests/test_contract_receipts.py` (111), `tests/test_i64.py` (108), `tests/test_s3_2_contract_doc.py` (103), `tests/test_u64.py` (98), `tests/test_contracts.py` (91), `tests/test_sqrt_oracle.py` (91), `tests/test_repro_benchmark.py` (90), `tests/test_adjusted.py` (89), `tests/test_bootstrap_effects.py` (82), `tests/test_browser_matrices.py` (80), `tests/fixtures/explorer-archive.json` (79), `tests/test_spearman.py` (78), `tests/test_s1_4_contract_doc.py` (76), `tests/test_bootstrap.py` (73), `tests/test_browser_f64.py` (73), `tests/js/test_f64_oracle.mjs` (70) = 1510 lines.
- `python3 -m py_compile ...` => `PY_COMPILE_OK`.
- 14 modules: `PYTHONPATH=src:tests python3 -m unittest ...` => `Ran 89 tests in 3.375s`, `OK`.
- `test_sqrt_oracle`: `Ran 2 tests in 0.111s`, `OK`.
- `explorer-archive.json`: JSON load OK.
- `generate_f64_oracle_vectors.py | node tests/js/test_f64_oracle.mjs` => PASS (169 input pairs, 2028 checks).
- `generate_sqrt_oracle_vectors.py | node tests/js/test_sqrt_oracle.mjs` => PASS (140 binary64 inputs).

STATUS: complete
