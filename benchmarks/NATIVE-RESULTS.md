# Native comparison report (slice)

- format: nova-native-compare/0.1
- all_output_ok: true
- workload: benchmarks/native-comparisons/add.* + examples/add.json

| name | output_ok | run_seconds | artifact_bytes | notes |
|---|---:|---:|---:|---|
| c | true | 0.000787 | 15960 | compiled executable |
| rust | true | 0.00099 | 4606856 | compiled executable |
| python | true | 0.011142 | 8020928 | python interpreter size (not program binary) |
| nova-native | true | 0.000963 | 16144 | compiled executable |
