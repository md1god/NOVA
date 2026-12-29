# Experimental NOVA WebAssembly build CLI

## Summary
- Added `nova-build` to compile a NOVA Text or Core Graph JSON module into a WebAssembly binary for the existing experimental WASM backend.
- The selected graph is validated and compiled before output is published.
- Output publication is atomic; existing files are not replaced unless `--force` is supplied.
- Unsupported types and operations remain fail-closed.

## Scope and limits
- Target: WebAssembly (wasm32), not native CPU executables.
- Supported values and operations are exactly those accepted by `nova.wasm.compile_graph`.
- This does not add new Core semantics, a native compiler, linker integration, or a sandbox.

## Verification
- Added `tests/test_build.py` for NOVA Text compilation, output safety, explicit replacement, missing directories, and unsupported-feature rejection.
- PR CI evidence: pending.

STATUS: in_progress
