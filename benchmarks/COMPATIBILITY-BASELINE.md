# NOVA v0.1 Compatibility Baseline

**Status:** Recorded baseline (U0-3)  
**Baseline commit:** `b9741a93f44ba3e71ad354f1d3f9aee9e1ee9160` (origin/main)  
**Package version:** `0.1.0` (`pyproject.toml`)  
**Recorded:** 2026-12-29 (local CI-equivalent run on Codespace; see evidence below)

## Purpose

Freeze the current v0.1 observable behavior as a compatibility baseline so future
changes can detect drift deliberately. This baseline is evidence, not a claim of
production readiness.

What is frozen here:
- the conformance corpus inventory (`conformance/valid` + `conformance/invalid`)
  and the expected result/error contract for every case;
- per-backend conformance outcomes for the reference interpreter, Python backend,
  and WebAssembly backend (supported subset; unsupported cases are explicit);
- a recorded full CI-equivalent run of the commands defined by
  `.github/workflows/tests.yml` on the baseline commit.

What is NOT claimed:
- no new semantics, no expanded support matrix, no security/sandbox claim;
- WASM "unsupported" cases remain unsupported (not passes);
- a local Codespace run is evidence of the recorded commands; the GitHub Actions
  PR run is the canonical hosted CI record for the merged/pending change.

## Artifacts

- Machine-readable baseline: `conformance/compatibility-baseline/v0.1-baseline.json`
- This document: `benchmarks/COMPATIBILITY-BASELINE.md`
- Guard test: `tests/test_compatibility_baseline.py`

## Baseline summary (from `v0.1-baseline.json`)

- Conformance cases: **146** total (**69 valid**, **77 invalid**).
- Interpreter (`nova.core.execute_module`): **146 passed / 0 unsupported / 0 failed**.
- Python backend (`nova.pybackend.execute_module_compiled`): **146 passed / 0 unsupported / 0 failed**.
- WASM backend (`nova.wasm.execute_module_wasm`, Node available): **102 passed / 44 unsupported / 0 failed**.

The JSON records per-case status for every case/backend so behavior drift is visible
at case granularity.

## How to verify

From the repo root (with the package importable, e.g. `PYTHONPATH=src` or editable install):

```sh
python -m unittest tests.test_compatibility_baseline -v
python -m nova.conformance conformance
python -m nova.conformance conformance --backend python
python -m nova.conformance conformance --backend wasm
```

The test fails if the conformance inventory or recorded interpreter/python case
statuses drift from the baseline.

## Recorded full CI-equivalent run

Environment (local Codespace):

- Python: 3.14.2
- Node: v24.22.2
- Platform: Linux-6.8.0-1030-azure-x86_64-with-glibc2.39 (x86_64)
- Baseline/worktree commit: `b9741a93f44ba3e71ad354f1d3f9aee9e1ee9160`

Commands executed (matching `.github/workflows/tests.yml`):

| Command | Result |
|---|---|
| `python -m unittest discover -s tests -v` | PASS (see test-run log; full suite green) |
| `python -m nova.conformance conformance` | PASS — 146/146 cases conform on backend 'interpreter' |
| `python -m nova.conformance conformance --backend python` | PASS — 146/146 cases conform on backend 'python' |
| `python -m nova.conformance conformance --backend wasm` | PASS — 102/146 conform, 44 unsupported by backend (not passes), 0 failed |
| `python tools/reproducibility_experiment.py --report experiment-report.json --repeats 100` | PASS — 20/20 correct; 20/20 receipts reproduced; 20/20 tampered results rejected; negative control reproduced wrong algorithm as expected |
| `nova examples/add.json` / `nova examples/add.nova` | PASS — both return `{"answer": 42}` |
| `nova-receipt make/verify examples/inputs.nova --input x=40 --input y=2` | PASS — VERIFIED (no contracts checked) |
| `nova-receipt make/verify examples/euler_primes.nova` | PASS — VERIFIED (all ensures hold) |
| `nova-receipt make/verify examples/collatz_claim.nova --graph main --input start=837799` + grep VIOLATED | PASS — VERIFIED (ensure VIOLATED, expected refutation) |
| `node tests/js/verify.mjs euler.json` | PASS — `{"status":"verified","problems":[],"contracts":"holds"}` |

Notes:
- This record captures the v0.1 behavior on the baseline commit. The PR's GitHub
  Actions run provides the hosted CI record for the change itself.
- The f64 portability oracle jobs defined in `tests.yml` run on GitHub-hosted
  runners (Ubuntu x64/ARM64 matrix) and are not re-run in this Codespace record.