# S6-3 Deterministic Performance Baseline

Status: draft baseline slice (docs/scripts/tests only). This is **not** a cross-environment performance proof.

## Goal

Provide a re-runnable local baseline for pinned NOVA workloads with:
- pinned inputs/workloads (deterministic),
- deterministic counters (`inputs_digest`, `result_digest`, `node_trace_count`),
- local wall-clock timing measurements (`time.perf_counter_ns`),
- no paid services, no network dependency.

## Owned artifacts

- `scripts/perf_baseline.py` — baseline runner (pinned cases, JSON report).
- `tests/test_perf_baseline.py` — pinned/counter determinism tests.
- `docs/S6-3-PERF-BASELINE.md` — this note.

## Pinned workloads (v0)

The runner defines fixed cases in code (no external fixtures):

| Case | What it measures | Pinned input |
|---|---|---|
| `i32_chain` | small checked i32 arithmetic graph | `x=7` |
| `loop_fold_sum` | bounded `core.loop.fold` sum loop | `limit=100` |
| `region_if` | `core.region.if` selection over pure scalar regions | `x=9` |
| `f64_mean_variance` | f64 array stats (`core.f64a.mean`, `core.f64a.var.sample`) | `xs=[0.1..10.0]` (100 values) |

For each case the runner:
1. executes once with `node_trace` to capture deterministic `node_trace_count` and `result_digest`;
2. executes `--iterations` timed runs;
3. fails if any timed run produces a different `result_digest`.

## How to run

```powershell
$env:PYTHONPATH='src'
py scripts/perf_baseline.py --iterations 7
py scripts/perf_baseline.py --iterations 7 --output C:\Users\DiDo\AppData\Local\Temp\opencode\nova-perf-baseline.json
```

Run owned tests:

```powershell
$env:PYTHONPATH='src'
py -m unittest tests.test_perf_baseline -v
```

## Report schema (`nova.perf-baseline/0.1`)

Top-level fields:
- `schema`
- `determinism` (declares what is pinned/deterministic vs environment measurement)
- `environment` (Python/platform/machine snapshot)
- `iterations`
- `cases[]` with `name`, `graph`, `inputs_digest`, `result_digest`, `node_trace_count`, `timing_ns{min,max,mean,median}`, `samples_ns[]`

## Claim limits (explicit)

- **Deterministic/re-runnable here means**: same pinned workload definitions + same inputs + same result/counter expectations.
- **Wall-clock timings are environment measurements only**. They depend on machine, OS, Python build, CPU state, background load, thermal state, etc. Do not treat them as cross-environment proof or a universal performance claim.
- `node_trace_count` is an interpreter trace count for the reference execution path; it is not a portable cost model across backends.
- This baseline does not modify runtime/backends and does not define normative performance budgets.
- No statistical significance claim is made; the runner reports simple min/max/mean/median over local samples.

## Suggested ROADMAP-PROGRESS update (for coordinator only; NOT applied)

`S6-3` -> `PARTIAL` (baseline slice): "Added deterministic pinned perf baseline runner (`scripts/perf_baseline.py`) + owned tests (`tests/test_perf_baseline.py`) + doc (`docs/S6-3-PERF-BASELINE.md`) reporting deterministic counters and local wall-clock timings. Limits: environment measurement only, interpreter trace count not a cross-backend cost model, no normative perf budget/freeze."
