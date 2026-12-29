# Native AOT conformance integration

## Implementation
- Added execute_module_native as an adapter for the shared four-argument conformance executor contract.
- The adapter validates and binds graph inputs, builds a temporary host-native executable, passes positional scalar arguments without a shell, runs with a bounded timeout, and parses the JSON output object.
- NativeUnsupported carries unsupported_by_backend = True and the C6 unsupported-backend code/category. The shared harness marks out-of-subset fixtures as skipped, not passed.
- Checked overflow, division-by-zero, and graph precondition/postcondition failures remain runtime errors and are matched against invalid fixtures.
- Added focused adapter tests and the full-corpus CI command nova-conformance conformance --backend native.

## Scope and limitations
- This verifies only the existing C11 bootstrap subset: scalar i32/bool, checked arithmetic, wrapping add/sub/mul, comparisons, bool operations, and graph require/ensure.
- Capabilities/effects, i64/u64/f64, strings, arrays/tensors, loops/regions, functions/imports, stable ABI/FFI, cross-compilation, debug symbols, and a sandbox remain unsupported.
- Native runtime error payloads are not yet the complete stable cross-backend C6 contract.

## Verification
- Focused tests cover supported valid fixtures, runtime failures that must not be skipped, and an unsupported f64 fixture.
- PR CI run [52561970159](https://github.com/md1god/NOVA/actions/runs/52561970159) passed on the code commit: Native 95/146 fixtures passed, 51 explicitly unsupported cases skipped, and zero failures. This result repeated on Python 3.10, 3.12, and 3.13. Each Python job passed 1,441 unit tests (five optional skips); interpreter and Python conformance were 146/146 each; WASM was 102/146 with 44 unsupported skips and zero failures. f64 oracle jobs passed on Ubuntu x64 and ARM64.
- Read-only audit [52561970836](https://github.com/md1god/NOVA/actions/runs/52561970836): actionlint and zizmor succeeded. Trivy ran but reported no scan targets; this is not claimed as a complete dependency vulnerability scan.

STATUS: verified (partial)
