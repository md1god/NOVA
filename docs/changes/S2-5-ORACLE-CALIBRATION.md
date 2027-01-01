# S2-5-ORACLE-CALIBRATION

## Acceptance criteria
- [x] Extend independent calibration/coverage checks for S2-5 two-proportion power/MDE against the independent exact-Fisher oracle (stdlib-only reference, no `nova` imports).
- [x] Cover null/size, endpoint, signed-seed, and MDE-boundary cases with deterministic expected values from the oracle.
- [x] Existing S2-5 tests remain green.

## Evidence
- Codespace `humble-invention-97xqqwggw5jv37w9r` (`/workspaces/NOVA`), branch `agent/cs/s2-5-oracle-calibration`.
- `PYTHONPATH=src python3 -m unittest tests.test_s2_5_power -v` -> 9 tests OK (includes new `test_extended_calibration_grid_matches_independent_oracle`).

## Limits
- Finite fixed grid only; not a formal statistical proof or exhaustive coverage.
- S2-5 remains partial: broader calibration campaign and WASM scope decision remain.

STATUS: partial
