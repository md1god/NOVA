# Limits benchmark · قياس الأداء عند الحدود الموثقة

Command: `PYTHONPATH=src python benchmarks/limits_bench.py --repeats 5 --warmup 1 --json benchmarks/results-limits-2026-12-23.json`

Environment recorded in the JSON: CPython 3.13.7, Windows 10 (10.0.19045), x86-64, 4 logical CPUs; one shared local machine, not an isolated benchmark host or a CI runner. Times are medians of 5 samples after 1 warm-up call, in milliseconds; peak allocation is `tracemalloc` Python memory for one separate call (excluding untracked C allocations and interpreter overhead). Default workload sizes equal `nova.DEFAULT_LIMITS`: 100,000 nodes per graph, 250,000 nodes total, and 1,000,000 array elements.

| workload | size | median ms | min ms | stdev ms | traced peak bytes |
|---|---|---:|---:|---:|---:|
| `parse_text_limit` | 100,000 nodes | 443.310 | 433.614 | 7.251 | 95,677,228 |
| `validate_total_limit` | 250,000 nodes | 2394.871 | 2387.606 | 4.993 | 75,577,353 |
| `reject_node_limit` | 100,001 nodes | 0.014 | 0.012 | 0.044 | 2,402 |
| `reject_total_limit` | 250,001 nodes | 1925.240 | 1920.196 | 5.272 | 75,577,353 |
| `interpret_limit` | 100,000 nodes, `Budget(100000,100000,100000)` | 1286.222 | 1282.854 | 26.903 | 62,544,140 |
| `array_sum_limit` | 1,000,000 `f64` elements | 936.350 | 933.049 | 5.663 | 8,655,611 |

What these numbers show:

- Parsing a maximum-size NOVA Text graph (100,000 constant nodes) takes about 0.44 s and peaks at about 96 MB of traced Python allocations in this run.
- Validating the maximum total of 250,000 nodes takes about 2.4 s and peaks at about 76 MB of traced allocations for the validation structures. This is validation cost, not a runtime timeout.
- One graph over `max_nodes_per_graph` (100,001 nodes) is rejected in about 0.014 ms: the per-graph count check happens before node-by-node validation. In contrast, 250,001 total nodes across three graphs is rejected only after the first two 100,000-node graphs have been fully validated (about 1.9 s here), because the total counter is updated as graphs are traversed. A future validation preflight could reject the total earlier, but that would be a semantic change requiring its own error-order tests.
- Interpreting a 100,000-node graph with matching `max_steps`, `max_work`, and `max_cells` budgets takes about 1.29 s because `execute_module` validates on every call; this is not a wall-clock guarantee. The `Budget` is not a sandbox.
- Summing a maximum-length `f64[]` (1,000,000 elements) takes about 0.94 s including validation and interpretation. The fixture builds the array with `[1.25] * length` (shared Python float object), so the 8.66 MB traced peak is a lower bound on an array of distinct values; JSON parsing and element validation costs are included in the measured call.

Limitations: one hardware/OS/Python combination, 5 samples, shared machine, Python `tracemalloc` only (not RSS and not C-level arithmetic memory), and no claim about native code or other targets. The point is to provide a reproducible harness at the documented limits and a baseline for future compiler work, not a universal performance claim. `--smoke` runs tiny workloads to check the harness and is exercised by `tests/test_limits_bench.py`.
