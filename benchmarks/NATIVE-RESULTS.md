# Native comparison report (slice)

- format: nova-native-compare/0.2
- all_output_ok: true
- workloads: add, arith, mul

## Workload: add
- expected: 
- all_output_ok: true

| name | output_ok | run_seconds | artifact_bytes | notes |
|---|---:|---:|---:|---|
| c | true | 0.000978 | 15960 | compiled executable |
| rust | true | 0.001216 | 4492328 | compiled executable |
| python | true | 0.010957 | 31159280 | python interpreter size (not program binary) |
| nova-native | true | 0.000926 | 16144 | compiled executable |

## Workload: arith
- expected: 
- all_output_ok: true

| name | output_ok | run_seconds | artifact_bytes | notes |
|---|---:|---:|---:|---|
| c | true | 0.00093 | 15968 | compiled executable |
| rust | true | 0.001147 | 4492384 | compiled executable |
| python | true | 0.010766 | 31159280 | python interpreter size (not program binary) |
| nova-native | true | 0.000934 | 16144 | compiled executable |

## Workload: mul
- expected: 
- all_output_ok: true

| name | output_ok | run_seconds | artifact_bytes | notes |
|---|---:|---:|---:|---|
| c | true | 0.000925 | 15968 | compiled executable |
| rust | true | 0.001151 | 4492376 | compiled executable |
| python | true | 0.01063 | 31159280 | python interpreter size (not program binary) |
| nova-native | true | 0.000931 | 16144 | compiled executable |

