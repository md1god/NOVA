# Interoperability (U18-5 slice)

## Status
Established process + initial internal record (see limits).

## Current interop surfaces (evidence-backed)
- C ABI / FFI slices: src/nova/ffi/ (c/rust/python/javascript slices and tests present on main).
- Native C backend wrapper: src/nova/backends/codegen.py over existing native lowering (slice).
- WASM module/validation: src/nova/wasm.py (existing code/tests; conformance scope tracked separately).

## Rules
- Interop claims must name the tested surface and test evidence.
- No claim of full cross-language parity without conformance + independent runs.
- ABI/layout claims require explicit struct/layout tests.

## Events
Interoperability/independent-implementation events are established by docs/standards/interop-events.md with machine-checked records under docs/standards/interop-events/.

## Open
- Full ABI spec versioning.
- Cross-runtime conformance matrix.
- Independent external implementation parity (depends on U18-3).
