# NOVA v0.1 Type and Operation Coverage

**Status:** implementation inventory for the current default branch; not a promise of future support.  
**Related:** [Core specification](../spec/NOVA-IR-v0.1.md), [support matrix](support-matrix.md), [baseline audit](AUDIT-BASELINE.md).

## Type coverage

| Type | Constant node accepted | Runtime input accepted | Registered operation signatures | Current interpretation |
|---|---:|---:|---:|---|
| `bool` | yes | yes | yes | Supported in the implemented boolean/i32 subset |
| `i32` | yes | yes | yes | Supported in the implemented checked/wrapping arithmetic and comparison subset |
| `f64` | yes | yes | yes | Supported by Python implementations; browser verifier supports the documented scalar arithmetic/comparison subset |
| `f64[]` | yes | yes | yes | Python implementations support validated arrays; browser verifier supports `len`, `get`, `core.f64a.dot`, `sum`, `mean`, `min`, `max`, and bounded row-major `core.f64m.transpose`/`matmul`; WASM supports only one bounded `f64[]` input → `core.f64m.transpose` → one `f64[]` output using a checked 64-MiB aggregate batch-memory budget; WASM matmul and other array operations remain unsupported |
| `i64` | yes | yes | yes | Supported by Python executors and the browser verifier (BigInt-based checked arithmetic, comparisons, and explicit casts); browser differential tests cover arithmetic/overflow, all six comparisons, and both casts |
| `u32` | yes | no | no | Constant-only; not a general executable value type |
| `u64` | yes | yes | yes | Scalar operations supported by Python/browser/WASM; WASM uses unsigned i64 opcodes. `u64` is not accepted as loop/region state and no `u64[]` array type is supported. |
| `f32` | yes | no | no | Constant-only; binary32 rounding/serialization semantics are not established |
| `bytes[N]` | no | no | no | Specification-level proposal only |
| `tensor<T, shape>` | no | no | no | Specification-level proposal only |
| `tuple<T...>` | no | no | no | Specification-level proposal only |

A type accepted on a constant node is not automatically supported as an input, operation operand, ABI type, or portable backend value. The current validator's general input/value sets are narrower than its constant-type set. The `f32` constant path does not currently normalize to IEEE-754 binary32.

## Operation families

| Family | Current status |
|---|---|
| Constants and caller inputs | Implemented for the type subsets above |
| Checked and wrapping i32 arithmetic | Implemented |
| i32 comparisons and boolean logic/select | Implemented |
| Native AOT build path (`nova-native`) | Experimental: restricted scalar `i32`/`bool` Core subset lowered to generated C11 and compiled for the host; checked add/sub/mul/div/rem; wrapping add/sub/mul; comparisons, bool logic/select, runtime inputs, and graph contracts; no `i64`/`u64`/`f64`, arrays, loops, regions, effects, or stable ABI/FFI |
| Capability-gated trace effect | Narrow experimental slice |
| f64 scalar arithmetic/comparison | Implemented in Python paths; browser verifier supports the documented scalar subset |
| f64[] array access/aggregation, dot product, and selected matrix operations | Implemented in Python paths; browser verifier supports `len`, `get`, `core.f64a.dot`, `sum`, `mean`, `min`, `max`, `core.f64m.transpose`, and `core.f64m.matmul` (the matrix operations use explicit row-major shapes and bounded work) |
| Statistical operations | Implemented in Python paths: seeded permutation tests, bootstrap CI, p-value adjustment, discovery scan/split/confirmation, effect size and correlation |
| General functions, generics, records, enums, traits/interfaces | Not implemented as a complete language feature set |
| Bounded scalar `core.loop.fold` | Partial experimental extension: interpreter, Python backend, and browser verifier; scalar body values only; no nesting, capabilities, contracts, or arrays; browser replay capped at 5,000,000 body-node evaluations |
| Pure conditional `core.region.if` | Partial experimental extension: validator, interpreter, Python backend, browser verifier, and WASM; both pure scalar regions validated and only the selected branch executes; explicit same-typed inputs/result; pure nesting limited to 16 levels; recursive graph references rejected; no captures, effects, contracts, nested loops, or arrays; browser replay capped at 5,000,000 selected-region node evaluations; WASM supports lazy `bool`/`i32`/`i64` branches, including inside bounded loop bodies; `u64` is not a conditional-region state type; other branch types unsupported |
| General runtime branches, functions, and unbounded loops | Not implemented as a complete language feature set |
| `repeat` in NOVA Text | Bounded compile-time unrolling only; it does not add runtime control flow |
| Memory allocation, ownership, borrowing, pointers | Not implemented as a general memory model |
| Strings and text frequency | Partial: `str` inputs/constants, `core.str.normalize_arabic.arabic_1`, `core.text.token.frequency` and `core.text.ngram.frequency` in validator/interpreter/compiled-Python. Frequency results are versioned JSON strings; Browser/WASM/Native C11 remain unsupported. No general string standard library or typed map/list result exists. |
| WebAssembly backend | Experimental Node backend for a documented scalar/control-flow subset; unsupported features fail closed |
| Native CPU AOT backend | Experimental C11 bootstrap via `nova-native` for restricted scalar `i32`/`bool` only; not a general native compiler or stable ABI/FFI |
| GPU backend | Not implemented |

## Backend coverage summary

- **Validator/interpreter:** authoritative reference subset described by source and tests.
- **Python backend:** experimental lowering path; it shares the reference validator and Python runtime.
- **Browser verifier:** independently implemented, intentionally narrower, and must report unsupported features rather than claim verification.
- **Native AOT:** experimental C11 bootstrap for a restricted `i32`/`bool` scalar subset only; it is not evidence of general-purpose native code generation. C11 is a temporary lowering target, and LLVM/MLIR/Cranelift selection requires benchmark and semantic-parity evidence.
- **GPU:** no backend is implemented.

See [support-matrix.md](support-matrix.md) for the current executor comparison and budget limits.

## Freeze requirements before Core v1

1. Decide whether constant-only `u32`, `u64`, and `f32` should be removed from the accepted surface, explicitly retained as constant-only, or promoted to full supported types.
2. If `f32` remains, define exact binary32 conversion, rounding, overflow, serialization, and cross-backend test vectors.
3. Add explicit type/operator/backend capability declarations generated from one registry.
4. Require each supported type to have tests for constants, inputs, operation operands/results, serialization, receipts, and every claimed backend.
5. Keep specification proposals visibly separate from implemented support.


### u64 execution support

The unsigned 64-bit operations (checked add/sub/mul/div/rem, six comparisons, and explicit checked casts to/from i64) are supported by the validator, interpreter, compiled Python backend, browser verifier, and experimental WASM backend. WASM represents u64 as the i64 bit pattern and uses unsigned comparison/division/remainder opcodes; inputs and outputs are converted at the host boundary. This does not add u64 array support or units/uncertainty types.


### S2-5 two-proportion power (partial)

| Operation | Python interpreter | Compiled Python | Browser verifier | WASM |
|---|---|---|---|---|
| `core.stats.power.two_proportion` | Supported | Supported | Supported | Unsupported |
| `core.stats.mde.two_proportion` | Supported | Supported | Supported | Unsupported |

The operations use a seeded Monte Carlo two-sided Fisher exact test; they return an empirical power estimate or positive-increase MDE estimate, not a confidence interval. The browser verifier mirrors the SplitMix64 stream, exact rational Fisher comparison against exact binary64 alpha, and common-random-numbers bisection; it enforces the default input/work limits and reports `unsupported` above its 5,000,000-work-unit replay budget.


### Matrix operations (partial S1-4)

| Operation | Python interpreter | Compiled Python | Browser verifier | WASM |
|---|---|---|---|---|
| `core.f64m.transpose` | Supported | Supported | Supported | Unsupported |
| `core.f64m.matmul` | Supported | Supported | Supported | Unsupported |

The operations consume/return flat row-major `f64[]` with explicit dimensions; no first-class matrix type is implied. Products round to binary64, then each cell is accumulated exactly in integer multiples of 2^-1074 and rounded once.
