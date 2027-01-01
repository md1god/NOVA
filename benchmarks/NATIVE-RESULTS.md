# Native comparison report (slice)

- format: nova-native-compare/0.2
- all_output_ok: true
- workloads: add, arith

## Workload: add
- expected: 
- all_output_ok: true

| name | output_ok | run_seconds | artifact_bytes | notes |
|---|---:|---:|---:|---|
| c | true | 0.000785 | 15960 | compiled executable |
| rust | true | 0.001001 | 4606856 | compiled executable |
| python | true | 0.011155 | 8020928 | python interpreter size (not program binary) |
| nova-native | true | 0.000647 | 16144 | compiled executable |

## Workload: arith
- expected: 
- all_output_ok: true

| name | output_ok | run_seconds | artifact_bytes | notes |
|---|---:|---:|---:|---|
| c | true | 0.000659 | 15968 | compiled executable |
| rust | true | 0.000972 | 4606920 | compiled executable |
| python | true | 0.011051 | 8020928 | python interpreter size (not program binary) |
| nova-native | true | 0.000671 | 16144 | compiled executable |

