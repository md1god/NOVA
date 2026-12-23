# Benchmark results (one run, sandbox VM)

Command: `python benchmarks/bench.py --json benchmarks/results-sandbox-2026-12-20.json`
Environment: CPython 3.13.18, Linux x86_64 virtual machine, 2 vCPUs, shared sandbox (not an isolated benchmark host).
21 samples after 3 warm-up calls, garbage collection disabled while timing. Times are medians in ms.

| workload (nodes) | interpreter | backend compile | backend run | backend compile+run | hand-written Python |
|---|---:|---:|---:|---:|---:|
| chain (2001) | 13.8 | 53.8 | 0.084 | 53.8 | 0.095 |
| wide (4000) | 21.5 | 66.6 | 0.102 | 68.8 | 0.107 |
| mixed (5998) | 39.7 | 63.5 | 0.061 | 65.4 | 0.174 |

## What these numbers do and do not show

- Both NOVA paths pay a validation cost on every call to `execute_module`/`compile_graph` (about 13-40 ms here for 2-6k nodes). The interpreter pays it per execution; the Python backend pays it once plus Python's own `compile()` of the generated source.
- Executing already-generated code is about 150-400x faster than interpreting the same graph and comparable to hand-written Python. Compile cost means the backend only wins when one graph is executed repeatedly: break-even is roughly 2-4 runs in these workloads (compile time divided by interpreter time).
- The graphs have no external inputs, so every value is a literal. Hand-written baselines rebuild their data on each call where the generated code embeds it, so the `mixed` row slightly favours the generated code. Treat the hand-written column as a rough lower bound, not a fair head-to-head.
- Nothing here concerns native code, C, C++, Rust, or GPUs, and the workloads are synthetic. No claim that NOVA is faster than anything is made or implied. The roadmap still requires baselines against native implementations before any such claim.
- A first run of this benchmark exposed a defect in the backend (it recompiled the generated source on every `run`); that was fixed in the same change and is now covered by a test.

# WebAssembly backend: Collatz loop throughput (one run, 2026-12-23)

Command: `python benchmarks/wasm_collatz.py --json benchmarks/results-wasm-collatz-2026-12-23.json`
Environment: CPython 3.13.18, Node v22.23.5, Linux x86_64 VM with 2 vCPUs, shared sandbox. Single run, no repeats.
Workload: `examples/collatz_loop.nova` for every start in 1..N; throughput = loop-body evaluations per second. Total steps for starts 1..300 agree across all three executors (checked by the script).

| executor | starts | body evaluations | time (ms) | evaluations / second |
|---|---:|---:|---:|---:|
| wasm (Node; compile and instantiate excluded) | 200,000 | 23,138,602 | 167.8 | about 137.9 million |
| Python backend (compiled once) | 3,000 | 218,063 | 1,961.1 | about 111,000 |
| reference interpreter (validates on every call) | 400 | 20,541 | 1,149.3 | about 17,900 |

Caveats: one run on shared hardware; N differs per executor so each run stays short; the wasm figure excludes process start-up, compilation and instantiation and includes a BigInt call per start at the JavaScript boundary; the interpreter column includes per-call validation, as the public API does. Nothing here compares against native code, and no claim beyond this machine and this workload is made.

## Benchmarks at documented limits

`benchmarks/limits_bench.py` measures NOVA Text parsing, validation, over-limit rejection, interpretation, and `f64a.sum` at the default `nova.Limits` boundaries, including traced Python peak allocations. The recorded run and caveats are in [LIMITS.md](LIMITS.md).
