# Interoperability (U18-5 slice)

## Status
Partial/draft.

## Current interop surfaces (evidence-backed)
- C ABI / FFI slices: src/nova/ffi/ (c/rust/python/javascript slices and tests present on main).
- Native C backend wrapper: src/nova/backends/codegen.py over existing native lowering (slice).
- WASM module/validation: src/nova/wasm.py (existing code/tests; conformance scope tracked separately).

## Rules
- Interop claims must name the tested surface and test evidence.
- No claim of full cross-language parity without conformance + independent runs.
- ABI/layout claims require explicit struct/layout tests.

## Open
- Full ABI spec versioning.
- Cross-runtime conformance matrix.
- Independent implementation parity (depends on U18-3).
