# U17-1 Hardware workload analysis

Deterministic static analysis over real NOVA workloads from this repository.
Manifest: `nova-hardware-workloads` (0.1).

## Summary

- Workloads analyzed: 28
- Missing workload files: 0
- Total graphs: 34
- Total nodes: 12662
- Distinct op ids observed: 47

## Stable hot operations (by workload prevalence, then static count)

| op | workloads | static node count |
|---|---:|---:|
| `core.const` | 27 | 2164 |
| `core.input` | 10 | 28 |
| `core.i32.add.checked` | 8 | 103 |
| `core.bool.and` | 5 | 2076 |
| `core.i64.add.checked` | 5 | 11 |
| `core.i64.mul.checked` | 4 | 6 |
| `core.loop.fold` | 4 | 4 |
| `core.i32.eq` | 3 | 2028 |
| `core.i32.lt` | 3 | 2028 |
| `core.bool.select` | 3 | 48 |
| `core.i32.mul.checked` | 3 | 48 |
| `core.i64.eq` | 3 | 3 |
| `core.i64.le` | 3 | 3 |
| `core.i32.rem.checked` | 2 | 2033 |
| `core.bool.or` | 2 | 2027 |
| `core.i32.div.checked` | 2 | 10 |
| `core.i32.gt` | 2 | 3 |
| `core.i64.div.checked` | 2 | 2 |
| `core.i64.sub.checked` | 2 | 2 |
| `core.i32.ge` | 1 | 3 |

Note: a single large workload (e.g. `euler_primes`) can dominate raw node count; prevalence is the cross-workload stability signal.

## Node kinds

| kind | count |
|---|---:|
| `op` | 10465 |
| `value` | 2192 |
| `loop` | 4 |
| `branch` | 1 |

## Feature prevalence (workloads containing feature)

| feature | workloads |
|---|---:|
| `numeric` | 12 |
| `loop` | 4 |
| `control_flow` | 1 |
| `bytes` | 1 |

## Per-workload

| id | class | graphs | nodes | distinct ops | features |
|---|---|---:|---:|---:|---|
| `add` | example | 1 | 3 | 2 | - |
| `add` | example | 1 | 3 | 2 | - |
| `conditional_region` | example | 3 | 9 | 5 | control_flow, numeric |
| `collatz_loop` | example | 2 | 17 | 10 | loop, numeric |
| `euler_primes` | example | 1 | 12427 | 9 | - |
| `gauss_sum_identity` | example | 2 | 17 | 9 | loop, numeric |
| `nicomachus` | example | 2 | 19 | 8 | loop, numeric |
| `odd_square_identity` | example | 2 | 17 | 9 | loop, numeric |
| `permutation-test` | example | 1 | 6 | 4 | numeric |
| `trace` | example | 1 | 6 | 3 | - |
| `arith-add-sub-mul` | conformance | 1 | 5 | 4 | - |
| `bool-truth-tables` | conformance | 1 | 10 | 4 | - |
| `compare-all-relations` | conformance | 1 | 13 | 5 | - |
| `div-rem-truncate-toward-zero` | conformance | 1 | 36 | 3 | - |
| `assert-holds-and-select-array` | conformance | 1 | 7 | 5 | numeric |
| `bytes-basics` | conformance | 1 | 10 | 6 | bytes |
| `adjusted-only-ok` | conformance | 1 | 8 | 5 | numeric |
| `bootstrap-effect-intervals` | conformance | 1 | 7 | 4 | numeric |
| `capability-declared-unused` | conformance | 1 | 1 | 1 | - |
| `categorical-2x2` | conformance | 1 | 5 | 2 | numeric |
| `chi-square-2x2` | conformance | 1 | 5 | 2 | numeric |
| `compare-eq-lt` | conformance | 1 | 8 | 3 | - |
| `confirm-bh-family` | conformance | 1 | 7 | 4 | numeric |
| `contracts-hold` | conformance | 1 | 6 | 5 | - |
| `declaration-order-independent` | conformance | 1 | 3 | 2 | - |
| `diamond-shared-dependency` | conformance | 1 | 4 | 3 | - |
| `div-max-by-minus-one` | conformance | 1 | 3 | 2 | - |
| `empty-graph-no-outputs` | conformance | 1 | 0 | 0 | - |

## Notes

- This is static workload analysis (op/node presence and shape), not wall-clock hardware measurement.
- Workloads are real repository conformance/examples; no synthetic benchmark numbers are fabricated.
- Hot ops here are stable candidates for backend/codegen optimization priority; actual hardware hotspots require runtime profiling on target hardware.
