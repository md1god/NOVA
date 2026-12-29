# Native AOT bootstrap backend

## Implementation
- Added `src/nova/native.py`: validates NOVA Core Graph, lowers a deliberately restricted scalar subset to C11, and invokes a host C compiler to produce an executable for the host's default target.
- Added `nova.native.main` as a module entry point; a package console-script alias is pending integration after the parallel WebAssembly CLI PR is reconciled.
- The executable accepts graph inputs as positional command-line arguments and emits a JSON object on stdout.
- Native compilation uses argv without a shell, a timeout, temporary build files, and atomic publication. Existing output is protected unless `--force` is explicit.

## Implemented subset
- Types: `i32`, `bool`.
- Nodes: constants and inputs.
- Operations: checked/wrapping i32 arithmetic, i32 comparisons, and bool and/or/not/select.
- Graph `require` and `ensure` checks.

## Deliberate limitations
- No i64/u64/f64, strings, bytes, arrays, tensors, functions, imports, recursion, loops, regions, effects, capabilities, cross-compilation, stable ABI/FFI, debug information, or sandbox.
- The backend uses C11 as a bootstrap lowering target. It does not select C as NOVA's permanent IR or decide LLVM vs MLIR vs Cranelift.
- Native runtime error formatting is currently human-readable and is not yet the complete stable cross-backend error payload contract.

## Verification
- Added `tests/test_native.py` for native execution, reference parity, checked overflow, division by zero, wrapping, bools, contracts, input validation, unsupported types, output safety, and JSON output escaping.
- GitHub Actions verification is pending.

STATUS: in_progress
