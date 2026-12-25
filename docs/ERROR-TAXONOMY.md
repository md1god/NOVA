# NOVA error taxonomy (C6 / C9, accepted-experimental)

Status: **accepted-experimental, not frozen**. This documents the current S2-2 contract slice; it is not an independent review or a frozen Core v1 guarantee.

## Contract (C6)

- Machine-readable fields are the stable contract:
  - `code`: stable namespaced string (for example `nova.resource.step_budget_exceeded`).
  - `category`: stable category (`validation`, `execution`, `capability`, `resource`, `cancellation`, `unsupported`).
  - `payload`: JSON-safe object with structured details (shape is fixed per code; keys may be absent only when unknown).
  - `message`: human-readable, **non-normative** (may change).
- `NovaError.to_dict()` returns `{code, category, message, payload}`.
- `str(NovaError)` remains the human message for backward compatibility.

## Codes (current slice)

| Code | Category | Meaning | Typical payload keys |
|---|---|---|---|
| `nova.validation.error` | validation | Structural/semantic validation or parse error | context-specific |
| `nova.validation.invalid_input` | validation | Input/binding/value validation error | `where` |
| `nova.validation.unknown_graph` | validation | Requested graph is not present | `graph` |
| `nova.validation.unknown_operation` | validation | Unknown operation during validation | `op` |
| `nova.validation.limit_exceeded` | validation | Validation/static limit exceeded | `limit`, `kind` |
| `nova.execution.error` | execution | Generic execution error | context-specific |
| `nova.execution.divide_by_zero` | execution | Integer division/remainder by zero | `where`, `op` |
| `nova.execution.overflow` | execution | Checked arithmetic overflow / narrowing overflow | `where`, `op` |
| `nova.execution.precondition_failed` | execution | Graph precondition evaluated to non-true | `where`, `node`, `kind` |
| `nova.execution.postcondition_failed` | execution | Graph postcondition evaluated to non-true | `where`, `node`, `kind` |
| `nova.execution.assertion_failed` | execution | Runtime assertion/check failure | context-specific |
| `nova.capability.missing` | capability | Required capability was not granted | `where`, `capability`, `authority` |
| `nova.capability.revoked` | capability | Capability was revoked | `where`, `capability`, `authority` |
| `nova.capability.authority_mismatch` | capability | Granted capability authority does not match | `where`, `capability`, `expected`, `actual` |
| `nova.resource.step_budget_exceeded` | resource | Execution step budget exceeded (C9 safe point) | `where`, `limit`, `kind` |
| `nova.resource.work_budget_exceeded` | resource | Execution work budget exceeded (C9 safe point) | `where`, `limit`, `kind` |
| `nova.resource.cell_budget_exceeded` | resource | Execution cell/memory budget exceeded (C9 safe point) | `where`, `limit`, `kind` |
| `nova.resource.iteration_limit_exceeded` | resource | Loop iteration limit reached while still continuing | `where`, `limit`, `kind` |
| `nova.cancellation.cancelled` | cancellation | Host requested cancellation observed at a safe point | `where` |
| `nova.unsupported.error` | unsupported | Generic unsupported feature/backend case | context-specific |
| `nova.unsupported.operation` | unsupported | Operation not supported by selected backend/path | `op`, `where` |
| `nova.unsupported.backend` | unsupported | Backend cannot execute requested feature | context-specific |

Notes:
- Codes are additive; existing codes keep meaning. New codes may be added for new cases.
- Not every legacy raise site is individually recategorized yet; uncategorized legacy sites may still use `nova.validation.error` by default. New/modified runtime paths should use a specific code.

## Cancellation and safe points (C9)

Cancellation is cooperative and host-controlled (`execute_module(..., cancelled=callable)` and `execute_module_compiled(..., cancelled=callable)` in the Python interpreter and compiled-Python backend). The check is a safe point: NOVA does not interrupt arbitrary host code; it checks between graph nodes and before/through loop iterations.

Current safe points:
- before each graph node execution in both Python execution paths;
- before each loop iteration and before executing each loop-body node (`core.loop.fold`) in both Python execution paths;
- budget exhaustion points: step, work, and cell budget checks fail closed with resource codes;
- loop iteration limit exhaustion fails closed with `nova.resource.iteration_limit_exceeded`.

Behavior:
- cancellation raises `NovaError` with code `nova.cancellation.cancelled` and category `cancellation`;
- no partial success is returned; the run fails closed;
- the interpreter and compiled-Python backend raise the same structured cancellation code, category, message, and `where` payload at corresponding safe points;

## Compatibility

- Existing code catching `NovaError` and matching message text continues to work.
- Browser/WASM verifier is out of scope for this slice; it keeps its existing error surface (no Python structured-code misreporting is introduced by this change).
