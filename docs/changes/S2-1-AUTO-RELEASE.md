# S2-1-AUTO-RELEASE

## Acceptance criteria
- [x] `execute_module(..., auto_release_capabilities=True)` releases granted capabilities in deterministic order on success.
- [x] Same auto-release happens on execution error/cancellation path (original execution error wins if release also fails).
- [x] Default behavior unchanged (`auto_release_capabilities=False`).
- [x] `execute_module_compiled` supports the same opt-in auto-release.
- [x] Tests cover success/error/default/compiled.

## Evidence
- Codespace `humble-invention-97xqqwggw5jv37w9r` (`/workspaces/NOVA`), branch `agent/cs/s2-1-auto-release`.
- Failing-first: `tests/test_auto_release.py` failed with `TypeError: execute_module() got an unexpected keyword argument 'auto_release_capabilities'` before implementation.
- After implementation: `PYTHONPATH=src python3 -m unittest tests.test_auto_release` -> 5 tests OK.

## Limits
- Opt-in API only; does not force-close caller-supplied capabilities by default (backward compatible).
- Does not add new resource capability types (file/network/device) or WASM/browser cancellation parity.
- Does not prove OS/hardware isolation or GC/arena memory model.

STATUS: partial
