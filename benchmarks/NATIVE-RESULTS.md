# Native comparison report (slice)

- format: nova-native-compare/0.2
- all_output_ok: true
- workloads: add, arith, mul

## Workload: add
- expected: 
- all_output_ok: true

| name | output_ok | run_seconds | artifact_bytes | notes |
|---|---:|---:|---:|---|
| c | true | 0.001024 | 15960 | compiled executable |
| rust | true | 0.001248 | 4492328 | compiled executable |
| python | true | 0.011062 | 31159280 | python interpreter size (not program binary) |
| nova-native | true | 0.001005 | 16144 | compiled executable |

## Workload: arith
- expected: 
- all_output_ok: true

| name | output_ok | run_seconds | artifact_bytes | notes |
|---|---:|---:|---:|---|
| c | true | 0.001006 | 15968 | compiled executable |
| rust | true | 0.001328 | 4492384 | compiled executable |
| python | true | 0.011396 | 31159280 | python interpreter size (not program binary) |
| nova-native | true | 0.001035 | 16144 | compiled executable |

## Workload: mul
- expected: 
- all_output_ok: true

| name | output_ok | run_seconds | artifact_bytes | notes |
|---|---:|---:|---:|---|
| c | true | 0.001021 | 15968 | compiled executable |
| rust | true | 0.001221 | 4492376 | compiled executable |
| python | true | 0.011265 | 31159280 | python interpreter size (not program binary) |
| nova-native | true | 0.000993 | 16144 | compiled executable |

