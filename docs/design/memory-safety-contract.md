# Memory safety contract (U3-2)

**Status:** proposed design contract (Stage 3, U3-2). This is a verifiable
specification/model, not a runtime allocator, borrow checker, or GC.
**Depends on:** D-U3-1 (`docs/design/memory-model-decision.md`, accepted as the
Stage 3 direction). If D-U3-1 changes, this contract must be revised.
**Aligns with:** `docs/LIFETIME-AND-RESOURCE-CLEANUP.md` (S2-1, ADR-0020) and
the existing immutable-value/capability behavior in the Python reference.

## 1. Scope

This contract specifies the NOVA core rules for:

- lifetimes and lifetime states;
- allocation classes and deterministic release;
- layout and ABI-facing descriptors;
- aliasing and borrow rules;
- atomics and data-race-free shared access;
- unsafe boundaries and required preconditions.

It covers the semantic contract that future validators, runtimes, and backends
must enforce. It does not claim the current interpreter enforces every rule.

## 2. Core invariants

1. **Deterministic release.** Every owned value/resource has a deterministic
   release point (scope exit, explicit drop, region drop, capability close, or
   fail-closed cleanup path). Tracing GC finalizers are not semantic release.
2. **No use-after-move/drop.** A moved or dropped value cannot be read, written,
   moved, borrowed, or dropped again.
3. **No mutable aliasing.** At any point, a live value has either one mutable
   borrow or any number of immutable borrows, never both.
4. **Explicit sharing.** Shared ownership is opt-in (`shared_rc`), acyclic, and
   uses explicit atomic/count rules when crossing threads/tasks.
5. **Effects/resources are capability-gated.** Host resources (files, devices,
   network, services, trace handles) are released through explicit capability
   lifecycle rules; effect failure does not imply rollback.
6. **Unsafe is bounded.** Unsafe operations are rejected by safe validation
   unless they cross an explicit unsafe boundary with declared preconditions.
7. **Fail closed.** Unknown layout, unknown ordering, aliasing violation,
   lifetime violation, or missing unsafe precondition is a deterministic error.

## 3. Lifetimes

### 3.1 Categories

| Category | Meaning | Default aliasing |
|---|---|---|
| `scalar_copy` | bool/i32/i64/u64/f64/small fixed bytes; copied, no identity | no alias |
| `owned_value` | single-owner aggregate/value (array/record/string/bytes) | no alias |
| `borrowed_immutable` | read-only borrow of a live owner | immutable shared |
| `borrowed_mutable` | unique mutable borrow of a live owner | mutable unique |
| `region_handle` | handle to an explicit scoped arena/region | no alias / explicit handle |
| `shared_rc` | explicit opt-in acyclic counted shared handle | shared, mutation controlled |
| `resource_handle` | capability-gated external resource | unique owner unless explicitly shared |

### 3.2 States

`live` -> `borrowed_immutable`* -> `live`  
`live` -> `borrowed_mutable` -> `live`  
`live` -> `moved`  
`live` -> `dropped`

Invalid transitions are contract errors: use-after-move, use-after-drop, double
drop, drop/move while borrowed, mutable borrow with any other borrow active,
immutable borrow while mutable borrow active.

### 3.3 Borrow-state consistency

The explicit lifetime state and borrow counters MUST describe the same state. Borrow counts are plain non-negative integers; booleans and floating-point values are rejected:

- `live`: zero active immutable and mutable borrows;
- `borrowed_immutable`: one or more immutable borrows and zero mutable borrows;
- `borrowed_mutable`: exactly one mutable borrow and zero immutable borrows;
- `moved` or `dropped`: zero active borrows.

Beginning or ending a borrow with an inconsistent state/count pair is a contract
error. An end-borrow transition is valid only from its matching borrowed state;
it MUST NOT turn a moved or dropped value back into `live`.

### 3.3 Region lifetimes

Memory regions (arenas) are explicit lifetime scopes, distinct from control-flow
`core.region.if` regions.

- A region allocation is live only while its region is live.
- Region drop releases all region-owned allocations in one deterministic bulk
  action; individual allocations inside a region do not outlive the region.
- Handles/borrows escaping a dropped region are invalid (fail closed).
- Region reset/drop is idempotent only when explicitly modeled as a state
  transition; double-drop of a region handle is an error.

## 4. Allocation

Allocation kinds are semantic categories:

| Kind | Use | Deterministic release |
|---|---|---|
| `value` | inline/scalar/SSA values; no heap identity | automatic by scope/value semantics |
| `region_arena` | bounded scoped temporaries/buffers/graphs | bulk release at region drop/reset point |
| `shared_rc` | explicit acyclic shared ownership | release when strong count reaches zero at a defined drop point |
| `host_resource` | file/device/network/service/trace handle | explicit capability close/release; fail-closed on use after close |

Rules:

- Allocation is explicit in the contract; backends may optimize only when
  observationally equivalent.
- `host_resource` allocation/use requires a granted capability.
- `shared_rc` is not the default. It requires an explicit acyclic guarantee;
  cycles are rejected or require a separately specified cycle strategy (none in
  core). 
- Out-of-memory/limit exhaustion is a typed fail-closed error; partial effects
  follow S2-1/U3-3 effect rules (no silent rollback).

## 5. Layout

Layout descriptors are explicit (`name`, `size_bytes`, `align_bytes`,
`mutable`). `size_bytes` must be a multiple of `align_bytes`; alignment is a
positive power of two.

Initial scalar/handle contract layouts:

| Type | Size | Align |
|---|---:|---:|
| bool | 1 | 1 |
| i32/u32 | 4 | 4 |
| i64/u64/f64 | 8 | 8 |
| resource_handle/region_handle/rc_handle | 8 | 8 |

Aggregate rules (records/arrays/bytes/strings):

- Field/element offsets are deterministic and computed by declared ABI rules.
- Padding bytes are explicit; padding must not leak unspecified data across
  serialization/FFI boundaries.
- Arrays/strings/bytes carry explicit length/capacity metadata; bounds are
  checked before access.
- Layout is stable within a frozen ABI version; cross-version layout changes
  require an explicit version/compatibility decision.

## 6. Aliasing

Allowed aliasing modes:

- `no_alias`: unique owner/copy.
- `immutable_shared`: any number of immutable borrows, zero mutable borrows.
- `mutable_unique`: exactly one mutable borrow, zero immutable borrows.
- `unsafe_raw`: raw pointer/byte aliasing only inside an audited unsafe boundary.

Rules:

- Safe code cannot observe mutable aliasing.
- Borrowing does not extend lifetime past owner/region drop.
- Reborrowing is allowed only if it preserves the original mode constraints.
- Moving or dropping an owner invalidates all borrows.
- Shared RC handles may alias ownership but do not grant mutable aliasing of the
  pointee without an explicit synchronization/atomic contract.

## 7. Atomics

Atomics apply only to explicitly atomic targets. Shared mutable access without
an atomic/synchronization contract is forbidden (data race).

Supported ordering contract (subset):

- Load: `relaxed`, `acquire`, `seq_cst`
- Store: `relaxed`, `release`, `seq_cst`
- Read-modify-write/cmpxchg: `relaxed`, `acquire`, `release`, `acq_rel`, `seq_cst`

Rules:

- `release` is invalid for loads; `acquire` is invalid for stores.
- Atomic operations must specify ordering explicitly (no implicit host-default).
- Atomics do not replace ownership/capability checks; they only define memory
  synchronization for atomic targets.
- Non-atomic mutable cross-thread sharing is rejected by contract.

## 8. Unsafe boundaries

Unsafe boundaries are explicit and audited. They include:

- foreign calls (FFI/host);
- raw pointers;
- raw byte views/reinterpretation;
- manual alloc/release;
- unsynchronized shared mutation;
- layout transmutation.

Required preflight evidence (contract-level):

| Boundary | Required preconditions |
|---|---|
| foreign_call | declared FFI signature, capability checked, input layout validated, error mapping defined |
| raw_pointer | pointer non-null or option checked, target live, bounds known, alignment verified, aliasing rule satisfied |
| raw_bytes_view | target live, bounds known, alignment verified, no mutable alias |
| manual_alloc_release | allocator identity known, size/align valid, ownership transferred or released once, release on error path |
| unsynchronized_shared_mutation | single-thread proof or atomic contract, no data race |
| transmute_layout | source/target layouts known, bit pattern valid, no padding leak |

An unsafe boundary without its preconditions is a fail-closed contract error.
Passing the precondition model is necessary but not sufficient for real safety.

## 9. Executable model

`src/nova/lifetime.py` provides the U3-2 executable contract model:

- enums for categories/states/allocation/aliasing/atomics/unsafe boundaries;
- scalar/handle layout descriptors;
- borrow/transition checks (read/write/move/drop/borrow begin/end);
- atomic ordering validation;
- allocation and unsafe-precondition validation;
- `contract_summary()` for stable test/doc anchoring.

`tests/test_lifetimes.py` verifies this model.

## 10. Limits / not implemented

- No runtime borrow checker, allocator, region runtime, RC runtime, or atomic
  runtime is implemented in the interpreter/backends.
- No ABI proof or backend codegen/layout emission exists.
- No cross-thread scheduler/runtime exists; atomics are specified, not executed.
- No FFI/raw-pointer API is exposed by safe core operations.
- Existing Python/JS host memory management is an implementation detail.
- Final freeze depends on D-U3-1 remaining the accepted direction and on future
  implementation/conformance evidence (U3-3+).

