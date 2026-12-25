# S6-2 Reproducible Benchmark Run Harness

**Status:** small executable slice (S6-2).  
**Scope:** local reproducible benchmark harness for pinned NOVA workloads.  
**Not a claim:** wall-clock timing is an **environment measurement**, not a cross-environment proof.

## What this adds

- `scripts/repro_benchmark.py` — runs pinned benchmark cases and emits a machine-readable JSON report.
- `tests/test_repro_benchmark.py` — verifies schema/labels, deterministic counters/digest stability, and CLI output.

This slice does **not** modify `scripts/perf_baseline.py`, shared ledgers, README, or `src/nova/*`.

## Pinned workloads (deterministic inputs)

The harness uses a fixed case set (names/inputs/workloads are pinned in code):

1. `i32_chain` — small integer arithmetic graph.
2. `loop_fold_sum` — bounded `core.loop.fold` sum.
3. `region_if` — `core.region.if` branch selection.

For each case the harness executes the module, captures a node trace once, then runs timed iterations and checks that every iteration returns the same result digest.

## Deterministic vs environment-measured fields

Deterministic (stable for pinned inputs on a correct implementation):

- case `name`, `graph`
- `inputs_digest` (SHA-256 of canonical JSON inputs)
- `result_digest` (SHA-256 of canonical JSON result)
- `node_trace_count`
- `deterministic_report_digest` (SHA-256 of the deterministic report payload)

Environment measurement (not deterministic, not cross-environment proof):

- `timing_ns` samples/min/max/mean/median
- `environment` metadata (Python/platform/machine)

The report schema is `nova.repro-benchmark/0.1` and includes explicit labels:

- `label: "environment-measurement-not-cross-environment-proof"`
- `determinism.timing_fields_are_environment_measurement: true`
- `determinism.not_cross_environment_proof: true`

## Usage

From the repo root:

```powershell
py scripts/repro_benchmark.py --iterations 5
py scripts/repro_benchmark.py --iterations 5 --output .\bench-report.json
```

The command prints JSON to stdout. If `--output` is provided, the same JSON is written to that path.

## Reproducibility contract (narrow)

- Same pinned inputs/workloads should produce identical deterministic counters and `deterministic_report_digest` across runs on the same implementation.
- Timing may vary across runs/machines/loads; compare timing only as local environment measurement.
- A result digest mismatch is treated as a harness error (`non-deterministic result for case ...`).
