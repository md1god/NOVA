# Reject explicitly empty graph names

## Finding

The interpreter, compiled-Python compiler, and WASM compiler selected the default graph using a truthiness fallback (`graph_name or default_graph_name(...)`). An explicit empty string therefore silently selected and executed a different graph. The receipt API already treated only `None` as “use the default” and rejected `""` as an unknown graph.

## Repair

- Changed all three execution/compiler selection points to apply the default only when `graph_name is None`.
- Added one cross-entry-point regression test covering the interpreter, compiled Python, receipt creation, Python compilation, and WASM compilation.
- No graph execution semantics or valid default-selection behavior changed.

## Validation

- Regression is included in the standard unit-test suite.
- Full pull-request CI and security checks are required before merge; no local test result is claimed.

Note: PR #282 CI run 52114836314 passed.

STATUS: complete
