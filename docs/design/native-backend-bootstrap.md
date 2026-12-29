# Native AOT bootstrap backend

**Status: experimental prototype; not a stable backend contract.**

## Purpose

The native backend is an ahead-of-time (AOT) build path: NOVA Text or Core Graph JSON is validated, lowered to generated C11, and compiled by a host GCC/Clang-compatible C compiler into an executable for the host machine.

This is a bootstrap route to a real native executable while the long-term compiler architecture remains open. It does not freeze C as NOVA's permanent intermediate representation and does not select LLVM, MLIR, or Cranelift.

## Initial supported subset

- Types: `i32`, `bool`.
- Nodes: constants and runtime inputs.
- Operations: checked and wrapping i32 add/subtract/multiply; checked i32 divide/remainder; i32 comparisons; bool and/or/not/select.
- Graph inputs are passed as positional executable arguments in declaration order.
- Outputs are emitted as one JSON object on stdout.
- `require` and `ensure` are checked before successful output is published.

## Explicitly unsupported

- i64/u64/f64, strings, bytes, arrays, tensors, records, and aggregates.
- Functions, imports, recursion, loops, conditional regions, and multiple graph linking.
- Effects, capabilities, file/network access, tracing, and runtime resource accounting.
- Cross-compilation, target triples, stable ABI/FFI, debug information, and optimization-profile guarantees.
- A security sandbox. A generated executable has the host process's ordinary OS authority.

Unsupported features are rejected before invoking the native compiler. There is no silent fallback or semantic approximation.

## Safety and publication

- Compiler invocation uses an argument vector, never a shell command.
- Compilation has a bounded timeout.
- Source and intermediate artifacts are placed in a temporary directory.
- The output is atomically published; existing files are preserved unless `--force` is explicit.
- The host C compiler is an external build dependency. The generated executable is native to the host toolchain's default target.

## Next gates

1. Differential native-vs-interpreter tests over the full accepted subset, including boundary and invalid cases.
2. Independent review of integer and boolean semantic preservation.
3. Add typed function/module lowering only after the Core function contract and deterministic linking rules are ready.
4. Compare LLVM, MLIR, and Cranelift against representative NOVA workloads before selecting the long-term backend.
5. Expand target support only with explicit backend capability profiles and reproducible CI evidence.
