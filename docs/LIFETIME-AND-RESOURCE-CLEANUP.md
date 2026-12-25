# Lifetime and Resource Cleanup (S2-1)

**Status:** normative draft for S2-1 (docs/tests only; no runtime code change)  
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

**Implemented now:** `Capability(authority, handler, revoked)` is a mutable host-side handle. `execute_module` checks declared capabilities at graph start and re-checks at each effect (`checked_grant`). Missing/wrong/revoked capabilities fail closed with `NovaError`.
**Required:** explicit scope/expiry/revocation/delegation lifecycle rules (ADR-0021), deterministic cleanup for capability-owned external resources, and cancellation-safe revocation semantics.

### 2.4 Effects and external resources

- An effect is an explicit, ordered operation that may touch an external resource only through a granted capability.
- Effects are not transactional unless an operation explicitly defines a transaction contract. A host effect already performed before a later failure is observable and is not rolled back by NOVA.
- External resources (files, devices, network handles, host buffers) MUST have explicit owner and cleanup rules; cleanup MUST be attempted on success, error, and cancellation where possible.

**Implemented now:** only `core.i32.trace` is effectful (`Trace.Write`) and its handler is host-supplied. Handler failure aborts execution; prior host-observed effects are not rolled back (locked by tests). No file/device/network resource capabilities are implemented in core execution.
**Required:** resource-owning capabilities with deterministic close/release, partial-effect reporting for multi-step effect sequences, and host cleanup hooks for cancellation/abnormal termination (ADR-0021/ADR-0022).

### 2.5 Errors, cancellation, and cleanup

- Validation/runtime failures MUST fail closed with a deterministic `NovaError` (or host-boundary equivalent) and MUST NOT return a partial success result.
- Resource-limit exhaustion (`Budget`/`Limits`) is a fail-closed error, not a silent truncation.
- Cancellation is not yet a Core execution contract; when added it MUST define safe points and MUST run the same deterministic cleanup obligations as errors.

**Implemented now:** `Limits` bound validation/shape costs; `Budget` bounds steps/work/cells and raises `NovaError` on exceed. There is no cancellation token/API in the reference interpreter.
**Required:** cancellation safe points and stable cancellation/error propagation contract (S2-2 / ADR-0019/ADR-0022), plus deterministic cleanup on cancellation.

### 2.6 Receipts and artifacts

- A receipt/artifact is a serialized evidence object, not a live resource handle.
- Writing a receipt/artifact to disk is an explicit host action outside Core graph execution.
- Receipt creation MUST NOT mutate the caller-provided module value; verification MUST fail closed on malformed or non-reproducing evidence.

**Implemented now:** `make_receipt` returns a receipt dict and computes digests over canonical JSON; verification re-executes on interpreter and Python backends. File writing is performed by the caller/CLI (`nova-receipt` prints JSON; callers choose where to write). Receipt paths use deep copies where execution/contract projection is needed.
**Required:** explicit artifact lifecycle rules for larger resource-backed artifacts (files/archives) and host cleanup guarantees for partially written outputs.

## 3. Evidence (this change)

The S2-1 tests added with this change lock existing observable behavior only (no runtime code change):

- immutable/value-copy behavior for `f64[]` inputs and outputs (`core.f64a.append` produces a new value; caller input list is not mutated; exported output is a new list);
- fail-closed execution errors return no partial result;
- capability handles remain host-controlled mutable objects but are checked at effect boundaries (revocation/missing/wrong authority fail closed; existing effect tests cover handler failure non-rollback);
- `make_receipt` is observationally pure with respect to the caller's module dict.

Gaps intentionally left open (not claimed by this S2-1 slice): arena allocator implementation, cancellation API/safe points, external resource close/release APIs, WASM/host-boundary lifetime proof, and frozen Core v1 semantics.
