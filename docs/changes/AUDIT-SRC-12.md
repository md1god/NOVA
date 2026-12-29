# AUDIT-SRC-12

## Acceptance criteria
- [x] 23 remaining non-doc files audited (648 lines).
- [x] 18 Python files py_compile OK; 16 unittest modules pass.
- [x] JS sqrt oracle harness, verify/verify_many runs, TOML parse, and sketch review recorded.
- [x] `docs/audit/LEDGER.tsv` updated.

## Evidence
- Files: `tests/test_iris_experiment.py` (42), `tests/test_obs_resource_limits.py` (42), `tests/generate_f64_oracle_vectors.py` (40), `sketches/racing.nova` (39), `tests/test_limits_bench.py` (36), `tests/test_matrix_contract_doc.py` (36), `tests/test_split.py` (34), `tests/test_branch_prune_workflow.py` (32), `tests/test_threat_model_doc.py` (32), `tests/test_verifier_agreement.py` (31), `tests/test_confirm.py` (30), `tests/test_unittest_entrypoint_order.py` (29), `tests/js/test_sqrt_oracle.mjs` (27), `tests/test_contract_report.py` (26), `pyproject.toml` (24), `tests/test_muqattaat.py` (24), `tests/test_quran_explore.py` (24), `tests/test_diabetes_scan.py` (22), `tests/test_muqattaat_pooled.py` (22), `tests/test_nicomachus.py` (20), `tests/generate_sqrt_oracle_vectors.py` (19), `tests/js/verify_many.mjs` (12), `tests/js/verify.mjs` (5) = 648 lines.
- `python3 -m py_compile ...` => `PY_COMPILE_OK`.
- 16 unittest modules => 39 tests OK. `test_muqattaat` passed in 67.418s under 300s timeout (60s timeout was too short).
- `generate_sqrt_oracle_vectors.py | node tests/js/test_sqrt_oracle.mjs` => PASS (140 inputs).
- `node tests/js/verify.mjs examples/experiments/iris.receipt.json` => exit 0, expected unsupported-op JSON.
- `node tests/js/verify_many.mjs examples/experiments` => exit 0, `{"iris.receipt.json":"unsupported"}`.
- `pyproject.toml` => `TOML_OK`.
- `sketches/racing.nova` => line-reviewed illustrative sketch; intentionally non-executable in v0.1.

STATUS: complete
