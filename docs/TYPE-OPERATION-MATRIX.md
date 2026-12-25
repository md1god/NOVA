# NOVA v0.1 Type and Operation Coverage

**Status:** implementation inventory for the current default branch; not a promise of future support.  
**Related:** [Core specification](../spec/NOVA-IR-v0.1.md), [support matrix](support-matrix.md), [baseline audit](AUDIT-BASELINE.md).

## Type coverage

| Type | Constant node accepted | Runtime input accepted | Registered operation signatures | Current interpretation |
|---|---:|---:|---:|---|
| `bool` | yes | yes | yes | Supported in the implemented boolean/i32 subset |
| `i32` | yes | yes | yes | Supported in the implemented checked/wrapping arithmetic and comparison subset |
| `f64` | yes | yes | yes | Supported by Python implementations; browser verifier supports the documented scalar arithmetic/comparison subset |
| `f64[]` | yes | yes | yes | Supported by Python implementations with validation limits; browser verifier supports only `len`, `get`, `sum`, `mean`, `min`, and `max` (maximum 1,000,000 elements); its mean mirrors Python's exact-ratio fallback on fsum intermediate overflow |
| `i64` | yes | yes | yes | Supported by Python executors and the browser verifier (BigInt-based checked arithmetic, comparisons, and explicit casts); browser differential tests cover arithmetic/overflow, all six comparisons, and both casts |
| `u32` | yes | no | no | Constant-only; not a general executable value type |
| `u64` | yes | yes | yes | Scalar operations supported by Python/browser/WASM; WASM uses unsigned i64 opcodes. Loop/region state and arrays remain unsupported. |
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
| Capability-gated trace effect | Narrow experimental slice |
| f64 scalar arithmetic/comparison | Implemented in Python paths; browser verifier supports the documented scalar subset |
| f64[] array access/aggregation and selected vector operations | Implemented in Python paths; browser verifier supports only `len`, `get`, `sum`, `mean`, `min`, and `max` |
| Statistical operations | Implemented in Python paths: seeded permutation tests, bootstrap CI, p-value adjustment, discovery scan/split/confirmation, effect size and correlation |
| General functions, generics, records, enums, traits/interfaces | Not implemented as a complete language feature set |
| Bounded scalar `core.loop.fold` | Partial experimental extension: interpreter, Python backend, and browser verifier; scalar body values only; no nesting, capabilities, contracts, or arrays; browser replay capped at 5,000,000 body-node evaluations |
| Pure conditional `core.region.if` | Partial experimental extension: validator, interpreter, Python backend, browser verifier, and WASM; both pure scalar regions validated and only the selected branch executes; explicit same-typed inputs/result; pure nesting limited to 16 levels; recursive graph references rejected; no captures, effects, contracts, nested loops, or arrays; browser replay capped at 5,000,000 selected-region node evaluations; WASM supports lazy `bool`/`i32`/`i64` branches, including inside bounded loop bodies; other branch types unsupported |
| General runtime branches, functions, and unbounded loops | Not implemented as a complete language feature set |
| `repeat` in NOVA Text | Bounded compile-time unrolling only; it does not add runtime control flow |
| Memory allocation, ownership, borrowing, pointers | Not implemented as a general memory model |
| Strings, Unicode, files, networking, processes, databases | No general standard-library/API surface established |
| GPU, WASM, native CPU backends | No production backend established; Python and browser paths are experimental/reference subsets |

## Backend coverage summary

- **Validator/interpreter:** authoritative reference subset described by source and tests.
- **Python backend:** experimental lowering path; it shares the reference validator and Python runtime.
- **Browser verifier:** independently implemented, intentionally narrower, and must report unsupported features rather than claim verification.

See [support-matrix.md](support-matrix.md) for the current executor comparison and budget limits.

## Freeze requirements before Core v1

1. Decide whether constant-only `u32`, `u64`, and `f32` should be removed from the accepted surface, explicitly retained as constant-only, or promoted to full supported types.
2. If `f32` remains, define exact binary32 conversion, rounding, overflow, serialization, and cross-backend test vectors.
3. Add explicit type/operator/backend capability declarations generated from one registry.
4. Require each supported type to have tests for constants, inputs, operation operands/results, serialization, receipts, and every claimed backend.
5. Keep specification proposals visibly separate from implemented support.


### u64 execution support

The unsigned 64-bit operations (checked add/sub/mul/div/rem, six comparisons, and explicit checked casts to/from i64) are supported by the validator, interpreter, compiled Python backend, browser verifier, and experimental WASM backend. WASM represents u64 as the i64 bit pattern and uses unsigned comparison/division/remainder opcodes; inputs and outputs are converted at the host boundary. This does not add u64 array support or units/uncertainty types.


### Matrix operations (partial S1-4)

| Operation | Python interpreter | Compiled Python | Browser verifier | WASM |
|---|---|---|---|---|
| `core.f64m.transpose` | Supported | Supported | Supported | Unsupported |
| `core.f64m.matmul` | Supported | Supported | Supported | Unsupported |

The operations consume/return flat row-major `f64[]` with explicit dimensions; no first-class matrix type is implied.

Matrix accumulation contract: each scalar product is rounded to binary64, then each output cell is accumulated exactly in integer multiples of 2^-1074 and rounded once. Python uses arbitrary-precision integers; the browser verifier uses BigInt. This deliberately avoids order-dependent intermediate overflow.

### Power and MDE operations (partial S2-5)

| Operation | Python interpreter | Compiled Python | Browser verifier | WASM |
|---|---|---|---|---|
| `core.stats.power.two_proportion` | Supported | Supported | Unsupported | Unsupported |
| `core.stats.mde.two_proportion` | Supported | Supported | Unsupported | Unsupported |

These are seeded Monte Carlo estimates for a two-sided pooled two-proportion z test, not exact tests. Alpha is restricted to 0.10, 0.05, or 0.01. MDE is an upward risk-difference estimate using 32 bisection rounds.