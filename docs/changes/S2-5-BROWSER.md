# S2-5-BROWSER

## Acceptance criteria
- [x] Browser verifier registers and replays `core.stats.power.two_proportion` and `core.stats.mde.two_proportion`.
- [x] Browser output matches Python receipts on seeded and edge-grid cases (endpoint probabilities, degenerate margins, small samples, signed seed extremes, alpha extremes) without changing the Python oracle.
- [x] Browser enforces the same input checks and default input/work limits as the Python interpreter; invalid inputs fail closed.
- [x] Browser reports `unsupported` above an explicit 5,000,000-work-unit replay cap instead of approximating or silently substituting another computation.
- [x] WASM rejection tests remain intact; S2-5 stays partial because WASM parity and broader calibration/coverage remain open.

## Evidence
- Implementation: `web/nova-verify.mjs` adds the two OPS entries, exact binary64 rational decomposition (`f64ExactRatio`), exact Fisher rational p-value decision (`fisherExactRatio`) with the `n <= 10,000` contingency limit, SplitMix64 Bernoulli simulation using the Python 53-bit thresholds, and the 24-step common-random-numbers MDE bisection. Work is validated against `MAX_PERMUTATIONS = 100000` and `MAX_PERMUTATION_WORK = 20000000` (matching `Limits` defaults), then a browser replay cap `MAX_POWER_REPLAY_WORK = 5000000` returns `unsupported`.
- Tests:
  - `tests/test_conformance_agreement.py::test_s2_5_power_operation_replays_in_browser` now expects `verified` for the S2-5 receipt.
  - `tests/test_browser_verifier.py` adds seeded Python-vs-browser parity checks for both operations, invalid-input fail-closed checks, and forged-input replay-cap checks (`unsupported` above 5,000,000 work units, while above the 20,000,000 default limit is `failed`).
  - `tests/test_wasm.py::test_s2_5_power_operations_remain_unsupported` still requires WASM to reject both operations.
- Verification (Codespace `humble-invention-97xqqwggw5jv37w9r`, branch `agent/cs/s2-5-browser-power`):
  - Failing-first: new browser power/MDE tests failed with `unsupported` before the verifier implementation.
  - After implementation: targeted `python3 -m unittest tests.test_s2_5_power tests.test_browser_verifier tests.test_conformance_agreement tests.test_numeric_properties tests.test_wasm tests.test_threat_model_doc tests.test_docs_hygiene` passed on the final tree.
  - `node --check web/nova-verify.mjs` passed; `python3 tools/diff_guard.py --range origin/main...HEAD` reported no hits.
- Documents updated (English and Arabic where the document is bilingual): `README.md`, `FINDINGS.md`, `docs/statistical-power-contract.md`, `docs/support-matrix.md`, `docs/TYPE-OPERATION-MATRIX.md`, `docs/THREAT_MODEL.md`, `docs/FEATURE-STATUS.json`, `docs/ROADMAP-PROGRESS.md`, `docs/roadmap.md`, `docs/orchestration/task-registry.json`, and `tools/autopilot_tasks.json` (remaining S2-5 scope).

## Additional calibration coverage (this branch)
- Added a deterministic 24-case parameter grid against the independent stdlib Fraction/SplitMix64 oracle. The grid varies endpoint/interior probabilities, sample sizes, simulation counts, signed i32 seed extremes and alpha values. This is test coverage only; the Monte Carlo/Fisher contract is unchanged.

## Limits
- S2-5 remains partial: WASM remains unsupported for both operations, and independent calibration/coverage remains future work.
- Power output is an empirical Monte Carlo rejection fraction, not a confidence interval or guarantee; browser replay is capped at 5,000,000 work units and does not claim universal IEEE-754 or cross-runtime equivalence beyond the finite tested cases.

STATUS: partial
