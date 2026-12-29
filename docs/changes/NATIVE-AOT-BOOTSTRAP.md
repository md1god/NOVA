# Native AOT bootstrap backend

## Implementation
- Added `src/nova/native.py`: validates NOVA Core Graph, lowers a deliberately restricted scalar subset to C11, and invokes a host C compiler to produce an executable for the host's default target.
- Exposed the build driver as the `nova-native` package console command (`nova-native MODULE -o OUTPUT`), alongside `python -m nova.native`.
- The executable accepts graph inputs as positional command-line arguments and emits a JSON object on stdout.
- Native compilation uses argv without a shell, a timeout, temporary build files, and atomic publication. Existing output is protected unless `--force` is explicit.

## Implemented subset
- Types: `i32`, `bool`.
- Nodes: constants and inputs.
- Operations: checked i32 add/sub/mul/div/rem and wrapping add/sub/mul, i32 comparisons, and bool and/or/not/select.
- Graph `require` and `ensure` checks.

## Deliberate limitations
- No i64/u64/f64, strings, bytes, arrays, tensors, functions, imports, recursion, loops, regions, effects, capabilities, cross-compilation, stable ABI/FFI, debug information, or sandbox.
- Wrapping arithmetic uses explicit `uint64_t` intermediates before narrowing to `uint32_t`, avoiding dependence on target C integer-promotion width. C11 is a bootstrap lowering target only; it does not select C as NOVA's permanent IR or decide LLVM vs MLIR vs Cranelift.
- Native runtime error formatting is currently human-readable and is not yet the complete stable cross-backend error payload contract.

## Verification
- `tests/test_native.py` covers native execution/reference parity, checked overflow, division by zero, portable wrapping add/sub/mul boundaries, checked division/remainder boundaries, `INT32_MIN / -1` overflow versus `INT32_MIN % -1`, bools, contracts, input validation, unsupported types, output safety, and JSON output escaping.
- Hosted PR CI run [52553473423](https://github.com/md1god/NOVA/actions/runs/52553473423) passed on code commit `c1acb2c6b7c83f2a4b5fdee564f54e6bc864d6ce`: 1,434 unit tests on each of Python 3.10/3.12/3.13 (five optional SciPy/NumPy reference checks skipped), interpreter and Python conformance 146/146 each, WASM 102/146 with 44 explicitly unsupported and 0 failed, and f64 oracle jobs on Ubuntu x64/ARM64. The f64 oracle jobs test shared numeric portability and do not imply native f64 lowering.
- Repository maintenance/security audit [52553473931](https://github.com/md1god/NOVA/actions/runs/52553473931) passed `actionlint`, `zizmor`, and Trivy secret scanning with no secret findings. Trivy vulnerability/misconfiguration scanners found no supported files to scan; no complete vulnerability/dependency scan is claimed.

STATUS: verified (partial)
