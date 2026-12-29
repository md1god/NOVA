# Lifetime and Resource Cleanup (S2-1)

**Status:** normative draft for S2-1 (docs/tests + small runtime cleanup API; no frozen semantics)  
**Decision basis:** NOVA-ADR-0020 (C7, `ACCEPTED-EXPERIMENTAL`, not frozen) in `docs/CORE-V1-EXPERIMENTAL-ADRS.md`; NOVA-ADR-0008 remains the deferred parent decision.  
**Scope:** observable lifetime/cleanup rules for NOVA values, capability handles, effects, receipts/artifacts, and failure paths. This document does **not** freeze Core v1 memory semantics.

## 1. Normative direction (ADR-0020)

NOVA's prototype direction is:

- Values are immutable.
- Value storage is conceptually graph/region-scoped (an arena/region per evaluation) with deterministic release on success, error, cancellation, and host cleanup where possible.
- External resources are released through explicit capability/cleanup rules.
- Full ownership/borrowing and tracing GC are **not** chosen for v1.

This direction is experimental. A conforming frozen rule set still requires the S0-1/S0-2 decision path and independent review.

## 2. Rules

### 2.1 Values are immutable

- A NOVA value produced by validation/execution MUST be treated as immutable by NOVA semantics.
- No Core operation may mutate an existing value in place. Operations that conceptually "extend" a value (for example `core.f64a.append`) MUST produce a new value.
- Callers MUST NOT be able to observe mutation of an input value caused by normalization, execution, or result export.
- Executors/backends MAY share representations internally only when sharing is observationally invisible.

**Implemented now:** `f64[]` inputs are normalized to immutable Python tuples (`numeric.normalize`/`to_array`); graph results are exported as new JSON-friendly lists (`numeric.export`); `core.f64a.append` returns a new tuple; no mutating value operation exists. Python object identity is not part of NOVA semantics.
**Required (not yet implemented as a runtime contract):** an explicit arena/region ownership model for value storage across all backends/runtimes; formal aliasing/lifetime rules beyond current immutable-value behavior.

### 2.2 Value lifetime

- A value's semantic lifetime is bounded by the evaluation that produced it: input binding, node results, selected region/loop-body evaluations, and returned outputs.
- A runtime MUST NOT expose a value after its producing evaluation has failed closed.
- On normal completion, only the graph's exported outputs are observable results; intermediate node values have no public lifetime.
- On error, no partial graph result is returned.

**Implemented now:** `execute_module` keeps node values in an execution-local mapping for the duration of a run and returns only exported graph outputs. On `NovaError`/failure the exception propagates and no result dict is returned. Loop iterations compute next state as new mappings; body/branch evaluations are separate `execute_module` calls with bounded budgets. Memory is reclaimed by the host Python runtime/GC, not by an explicit NOVA arena.
**Required:** deterministic value-region release on success/error/cancellation/host cleanup where possible, stated as a runtime contract; cross-backend lifetime evidence (including WASM/host boundaries).

### 2.3 Capability handles and authority lifetime

- A capability is a host-supplied runtime handle that carries authority; a module/graph only declares required authority and never grants it.
- A granted capability MUST be checked before use (at graph admission and at each effect boundary).
- Revocation MUST fail closed: an effect attempted with a missing, wrong-authority, or revoked capability MUST raise a validation/runtime error and MUST NOT perform the effect.
- Capability lifetime/validity is host-controlled but NOVA-visible through the check-at-use rule. Handlers MUST NOT assume a capability remains valid after a failed check.

**Implemented now:** `Capability(authority, handler, revoked, closed)` is a mutable host-side handle. `execute_module` checks declared capabilities at graph start and re-checks at each effect (`checked_grant`). Missing/wrong/revoked capabilities fail closed with `NovaError`. `Capability.close()` deterministically releases a handler-owned resource (calls handler `close()`/`release()` once, marks the capability closed/revoked, idempotent) and is also available as a context manager (`with Capability(...) as cap:`) for deterministic scope-exit release. `release_capabilities(...)` closes capabilities in deterministic sorted-name order and attempts all handles before re-raising the first cleanup error. The `nova` CLI releases granted trace capabilities on both success and error paths. `execute_module`/`execute_module_compiled` accept opt-in `auto_release_capabilities=True` to release granted capabilities on execution-scope success, error, or cancellation (original execution error wins over secondary release errors).
**Required:** explicit scope/expiry/revocation/delegation lifecycle rules (ADR-0021), broader host-side resource-handle APIs for non-trace resources, and frozen cancellation-safe revocation semantics.

### 2.4 Effects and external resources

- An effect is an explicit, ordered operation that may touch an external resource only through a granted capability.
- Effects are not transactional unless an operation explicitly defines a transaction contract. A host effect already performed before a later failure is observable and is not rolled back by NOVA.
- External resources (files, devices, network handles, host buffers) MUST have explicit owner and cleanup rules; cleanup MUST be attempted on success, error, and cancellation where possible.

**Implemented now:** only `core.i32.trace` is effectful (`Trace.Write`) and its handler is host-supplied. Handler failure aborts execution; prior host-observed effects are not rolled back (locked by tests). Capability handles now provide deterministic `close()`/`release_capabilities()` cleanup for handler-owned resources; the CLI uses this on success/error. No file/device/network resource capabilities are implemented in core execution.
**Required:** resource-owning capabilities for real external resources (files/devices/network/host buffers) with automatic execution-scope cleanup hooks, partial-effect reporting for multi-step effect sequences, and host cleanup hooks for abnormal termination (ADR-0021/ADR-0022).

### 2.5 Errors, cancellation, and cleanup

- Validation/runtime failures MUST fail closed with a deterministic `NovaError` (or host-boundary equivalent) and MUST NOT return a partial success result.
- Resource-limit exhaustion (`Budget`/`Limits`) is a fail-closed error, not a silent truncation.
- Cancellation is an experimental execution contract (not frozen cross-backend): hosts MAY provide a cancellation check at safe points, which MUST fail closed and MUST run the same deterministic cleanup obligations as errors.

**Implemented now:** `Limits` bound validation/shape costs; `Budget` bounds steps/work/cells and raises `NovaError` on exceed. Reference interpreter/compiled Python accept an optional `cancelled` callback checked at node/loop/conditional safe points and fail closed with `nova.cancellation.cancelled`; tests lock that cancellation before an effect prevents the effect. Capability cleanup is available via `release_capabilities`/`Capability.close` (and used by CLI). `execute_module`/`execute_module_compiled` support opt-in `auto_release_capabilities=True` which releases granted capabilities on success, error, or cancellation (default remains manual for backward compatibility).
**Required:** frozen cross-backend cancellation/error propagation contract (ADR-0019/ADR-0022), default/mandatory cleanup semantics across all host entry points, and Browser/WASM parity for structured cancellation surfaces.

### 2.6 Receipts and artifacts

- A receipt/artifact is a serialized evidence object, not a live resource handle.
- Writing a receipt/artifact to disk is an explicit host action outside Core graph execution.
- Receipt creation MUST NOT mutate the caller-provided module value; verification MUST fail closed on malformed or non-reproducing evidence.

**Implemented now:** `make_receipt` returns a receipt dict and computes digests over canonical JSON; verification re-executes on interpreter and Python backends. File writing is performed by the caller/CLI (`nova-receipt` prints JSON; callers choose where to write). Receipt paths use deep copies where execution/contract projection is needed.
**Required:** explicit artifact lifecycle rules for larger resource-backed artifacts (files/archives) and host cleanup guarantees for partially written outputs.

## 3. Evidence (this change)

Tests in `tests/test_lifetime.py` lock observable behavior:

- immutable/value-copy behavior for `f64[]` inputs and outputs (`core.f64a.append` produces a new value; caller input list is not mutated; exported output is a new list);
- fail-closed execution errors and budget exhaustion return no partial result;
- cancellation before an effect fails closed (`nova.cancellation.cancelled`) and the effect does not run;
- opt-in `auto_release_capabilities=True` releases granted capabilities on cancellation and on runtime error (deterministic cleanup), while manual release remains available;
- handler failure does not roll back prior host-observed effects, but host cleanup remains possible via explicit capability release;
- `Capability.close()` / `release_capabilities()` provide deterministic, idempotent, best-effort-all-handles cleanup for handler-owned resources and revoke closed capabilities; `Capability` also supports context-manager scope-exit release;
- `make_receipt` is observationally pure with respect to the caller's module dict.

Gaps intentionally left open (not claimed by this S2-1 slice): arena allocator implementation, default (non-opt-in) automatic execution-scope cleanup for all caller-supplied capability lifetimes, real long-lived external resource capability types beyond trace/file-read scope (network/device/host-buffer handles), WASM/host-boundary lifetime proof, Browser/WASM cancellation parity, and frozen Core v1 semantics.


## Limits (English)

- Partial runtime/docs slice only; does not claim full S2-1 completion.
- No arena/region allocator or automatic execution-scope release of all intermediate runtime values (Python GC still owns memory).
- Automatic execution-scope capability cleanup is opt-in (`auto_release_capabilities=True`) for interpreter/compiled Python; default remains manual (`release_capabilities()` / `Capability.close()` / context manager) for backward compatibility.
- Only trace is a real effectful capability in core execution; file reads are capability-gated but do not hold long-lived external resource handles. No network/device/host-buffer resource capability types.
- Cancellation exists in interpreter and compiled Python backends but its cross-backend contract is not frozen and there is no Browser/WASM structured parity.

## ?????? (???????)

- ????? ????? (?????/????????/????? ????? ?????) ????? ??????? ?????? ?? S2-1.
- ?? ???? ??????? arena/region ??? ????? ?????? ??? ????? ??????? ????? ??????? (????? ?????? ?? ???? ??? GC).
- ????? ??????? ???????? ??? ???? ??????? ??????? (`auto_release_capabilities=True`) ?? ?????? ?????? ?????? ????????? ????? ????????? ???? ?????? (`release_capabilities()` / `Capability.close()` / context manager) ?????? ??? ???????.
- ?????? ????????? ???????? ?? ?????? ?? trace ???? ????? ??????? ????? ????? ????? ?? ????? ????? ???? ????? ???? ?????. ?? ???? ????? ????? ??????/???????/_buffers ??????.
- ??????? ????? ?? ?????? ?????? ?????? ???????? ??? ???? ??? ???????? ??? ????? ??? ???? ????? Browser/WASM ???? ??????? ??????.
