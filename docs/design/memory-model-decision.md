# U3-1 Memory Model Decision

Status: proposed design decision (Stage 3, U3-1). This document compares
candidate memory-management models for NOVA and records the recommended
direction. It is a decision/specification artifact, not an implementation,
proof, or benchmark result.

## Context

NOVA is a deterministic, verifiable execution-graph system. Current evidence in
this repository (Python reference interpreter, compiled Python backend, browser
verifier, limited WASM subset, receipts/canonical hashing, explicit
capabilities/effects, fail-closed validation) constrains any memory model:

- **Determinism and receipts.** The same accepted input must produce the same
  result and the same evidence shape. Hidden collection timing, allocator
  nondeterminism, or host-GC pauses must not change observable program results.
- **Inspectability.** Ownership/lifetime/resource facts should be representable
  in the graph, validator, and receipt evidence, not hidden in a runtime.
- **Explicit effects and authority.** Allocation, sharing, file/device handles,
  and cleanup are resource effects. They must align with NOVA capability/scope
  rules (S2-1 direction) rather than ambient runtime behavior.
- **Portability.** The model must be explainable across Python reference,
  browser/WASM, and future native backends. A design that only works with a
  host GC is not sufficient as the core contract.
- **Bounded failure.** Out-of-memory, use-after-release, double-release, alias
  violations, and cycle leaks must map to typed fail-closed outcomes.
- **No hidden runtime magic.** NOVA already avoids implicit behavior in its
  execution contract; memory management must follow the same rule.

Terminology note: `core.region.if` in `src/nova/regions.py` is a *control-flow
region* (a named conditional subgraph). This document uses "region" in the
*memory* sense (an arena/lifetime area). The names are related by scoping but
are not the same feature.

## Candidates compared

| Criterion | Ownership + borrowing | Memory regions/arenas | Reference counting (RC) | Tracing GC |
|---|---|---|---|---|
| Deterministic observable behavior | Strong when borrow/lifetime rules are static and allocation is explicit. | Strong when region creation/release is explicit and tied to scope. | Mostly strong for acyclic values; destructor/cleanup order must be specified. Cycles are a correctness risk. | Weak by default: collection timing and pauses are hard to make receipt-deterministic across hosts. |
| Auditability / receipt evidence | Good: ownership transfer, borrow, drop, and invalidation points can be recorded as explicit events. | Good: region create/allocate/reset/drop boundaries are explicit events. | Medium: refcount increments/decrements are frequent; logging all of them is noisy, but observable releases can be recorded. | Poor for core evidence: collector roots/GC points are runtime-internal and host-dependent. |
| Latency / predictability | Good: no GC pauses; costs are local to operations. | Very good: bulk release is O(1) per region; allocation can be bump-pointer. | Good for acyclic structures; cycle handling adds complexity/pauses if a cycle collector exists. | Poor to mixed: pause/throughput tradeoff, especially problematic for deterministic verification runs. |
| Memory safety | Strong for aliasing/lifetime/use-after-free when rules are enforced. Requires borrow checking or runtime checks at boundaries. | Strong for lifetime classes when objects do not outlive region; dangling handles require validation. | Prevents use-after-free for acyclic sharing but does not prevent leaks from cycles; shared mutation still needs alias rules. | Prevents use-after-free but not alias/data-race/resource-lifetime bugs; finalizers are nondeterministic. |
| Implementation complexity in NOVA | Medium-high in compiler/verifier; low runtime. Fits staged rollout (explicit ownership first). | Medium: straightforward allocator/lifetime model, but less flexible for long-lived shared graphs. | Medium: simple RC runtime, but cycle strategy, atomic RC, and deterministic drop points add rules. | High for a portable deterministic runtime; very high to make cross-backend deterministic. |
| WASM/browser portability | Good: no host GC required; maps to linear memory/structured handles. | Good: maps naturally to arenas in linear memory. | Good: runtime-managed counts work in WASM/JS/Python. | Poor as a core requirement: browser/host GC exists but is not a deterministic NOVA contract. |
| Native backend path | Good: aligns with C/Rust-like codegen and explicit drops. | Good: allocator and region lifetimes map to native arenas. | Medium: needs runtime support and atomic/non-atomic discipline. | High: requires runtime/GC integration per backend. |
| FFI / resource handles | Good: explicit owner for files/buffers/devices/capabilities. | Good for scoped resources; weak for resources that outlive a single scope unless promoted. | Medium: shared handles possible, but release timing and cycles need care. | Weak: finalizers are unsuitable for deterministic authority/resource release. |
| Formal verification / conformance fit | Strong: borrow/ownership invariants are local and checkable. | Strong: region lifetime invariants are simple. | Medium: acyclic/disjointness invariants needed; mutation + sharing is harder. | Weak: collector behavior is difficult to model and reproduce as core semantics. |

## NOVA-specific assessment

### Ownership + borrowing
Best fit for NOVA's core safety contract. It makes aliasing and lifetime visible,
supports deterministic drop points, and gives U3-2 a concrete basis for
move/borrow/alias/unsafe rules. The cost is upfront semantic complexity, but
that complexity is explicit and testable.

### Memory regions/arenas
Good fit as a *scoped allocation strategy* under ownership, especially for
bounded compute graphs, request-scoped buffers, and compiler/interpreter
temporaries. Pure region-only memory is too restrictive for long-lived shared
values and cross-scope resources.

### Reference counting
Useful as an explicit opt-in implementation for shared ownership of acyclic
values/resources when ownership is insufficient. It is not acceptable as the
only core model because cycles and implicit cleanup ordering create leaks or
nondeterminism risks. Atomic RC would also introduce cross-platform cost and
ordering questions that must be specified.

### Tracing GC
Not suitable as NOVA's core deterministic memory model. A host tracing GC may
exist under a Python/JS implementation detail, but NOVA semantics must not rely
on collector reachability, finalizer timing, or host pause behavior. GC can be
considered only as an implementation detail for non-receipt-critical host
tooling, never as the semantic authority for resource release.

## Decision

**D-U3-1 (recommended):** NOVA adopts a **deterministic ownership model with
explicit borrowing and scoped regions** as the core memory/lifetime contract.

- **Primary contract:** single ownership of resources/linear values; explicit
  move; explicit immutable/mutable borrow rules; deterministic drop/release
  points.
- **Scoped regions:** allowed as an explicit allocation/lifetime construct for
  bounded arenas and temporary graph execution; region lifetimes must be
  statically or dynamically validated with typed fail-closed errors.
- **Shared ownership:** allowed only through explicit opt-in counted handles
  (RC) for acyclic cases; cycle-creating graphs are rejected or require a
  separate, explicitly specified cycle-handling mechanism. RC is not the default
  for all values.
- **Tracing GC:** excluded from Core semantics and from receipt-critical
  resource management. No correctness, cleanup, or capability release may depend
  on tracing GC finalizers.
- **Resource release:** capability-gated resources (files, audio, network,
  device, services) require explicit deterministic release/close semantics;
  finalizers may at most be last-resort diagnostics in non-core tooling.

## Why this decision fits NOVA

1. It preserves deterministic receipts: drop/release happens at specified program
   points.
2. It makes safety evidence auditable: moves, borrows, region boundaries, and
   releases can be validated and recorded.
3. It fits current architecture: `core.region.if` already demonstrates explicit
   named regions for control flow; memory regions can reuse the "explicit scope"
   idea without conflating the two.
4. It keeps WASM/native paths viable: no dependence on host GC.
5. It leaves room for ergonomics: RC/arenas can be added as explicit strategies
   without changing the core safety contract.

## Implications for U3-2

U3-2 should specify, at minimum:

- object/value categories: copy/scalar, owned value, borrowed reference, region
  handle, shared counted handle, resource handle;
- lifetime states: live, moved, borrowed-immutably, borrowed-mutably, dropped;
- allocation primitives and whether allocation is a capability/effect;
- layout/ABI rules for scalars, arrays, records, and handles;
- aliasing rules (no mutable aliasing with live mutable/immutable borrows unless
  explicitly proven safe);
- atomics/concurrency interaction (RC/borrow rules across threads/tasks);
- unsafe boundaries: foreign calls, raw pointers/bytes views, manual
  allocation/release; required preconditions and typed failures;
- deterministic cleanup order for scope exit, error, and cancellation paths.

## Limits / not decided

- No runtime implementation is provided by U3-1.
- No borrow checker, region allocator, RC runtime, or GC integration exists as a
  result of this decision.
- Atomic memory model details are deferred to U3-2/U3-3.
- Cycle-collection strategy for RC (if ever allowed) is deferred; default stance
  is reject/avoid cycles.
- Performance claims are not made; this is a semantic direction decision.
- The existing Python implementation may still use host-language memory
  management internally; that is an implementation detail and must not leak into
  NOVA semantics.

## Evidence

- Task requirement: `tools/autopilot_tasks.json` U3-1 requires comparing
  ownership/borrowing, regions, reference counting, and tracing GC.
- NOVA constraints referenced: `README.md` (deterministic/explicit
  effects/receipts/experimental status), `src/nova/regions.py` (existing
  explicit control-flow regions), `docs/ROADMAP-UNIVERSAL.md` Stage 3 items.
- Verification for this task is the presence and content of this decision record
  plus repository tests/checks recorded in `docs/changes/U3-1.md`.
