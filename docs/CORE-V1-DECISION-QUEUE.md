# Core v1 semantic decision queue

**Status:** Research queue; no decision in this document is frozen.  
**Snapshot:** 2026-12-25  
**Baseline:** v0.1 implementation at `main` commit `c7aa8f9654a5472afd10a039817c2d80e99cf505`.  
**Parent design:** [Core v1 Semantic Design](CORE-V1-SEMANTIC-DESIGN.md).  
**Control-flow proposal:** [RFC-CONTROL-FLOW-001](RFC-CONTROL-FLOW-001.md).

This queue converts the current Core v1 blueprint into explicit decisions with evidence and acceptance tests. It deliberately separates v0.1 behavior from candidate v1 semantics. Listing an option does not select it.

## Decision queue

| ID | Decision area | Current state | Required decision / evidence |
|---|---|---|---|
| C1 | Canonical module identity and serialization | Open | Define canonical field ordering/encoding, duplicate-key behavior, numeric representation, Unicode normalization policy, hash scope, and version binding. Compare canonical JSON and a versioned binary encoding using cross-language golden vectors. |
| C2 | Stable identifiers and source locations | Open | Define module/graph/region/node/operation identity, uniqueness scope, generated identifiers, source spans, macro-expansion provenance, and diagnostic mapping. Test deterministic builds and source-map round trips. |
| C3 | Type universe and conversions | Partially evidenced in v0.1; v1 open | Specify integer widths/signedness, float formats/rounding/NaN/infinity/subnormals, arrays/tensors/records/unions, shape rules, explicit conversions, overflow, and serialization. Require boundary vectors and independent numeric oracles. |
| C4 | Structured control flow and region semantics | Draft RFC; not accepted | Review structured regions, typed parameters/yields, branch selection, loop condition order, state updates, termination, cancellation, and region ownership. Preserve v0.1 `core.loop.fold` and `core.region.if` meanings. Require adversarial scope/type/cycle/limit tests and cross-backend vectors. |
| C5 | Functions, modules, imports, and recursion | Open | Define function signatures, calls, module linking, symbol visibility, recursion policy, stack/resource behavior, and ABI boundaries. Test mutual references, cycles, version conflicts, and deterministic linking. |
| C6 | Error taxonomy and diagnostics | Open | Define stable machine-readable error codes/categories and payloads for validation, execution, unsupported backend, capability, cancellation, resource exhaustion, and partial effects. Human messages remain non-normative. Test cross-implementation error equivalence. |
| C7 | Memory, ownership, aliasing, and lifetime | Deferred by ADR-0008 | Compare ownership/borrowing, arenas/regions, reference counting, tracing GC, and explicit allocation against representative numeric, graph, FFI, and systems workloads. Define cleanup on success, error, cancellation, and host failure. |
| C8 | Effects, capabilities, and authority lifecycle | Narrow v0.1 subset; v1 open | Define capability identity, host grants, scope, expiry, revocation, delegation, effect ordering, and partial external effects. Include confused-deputy and revocation-race tests; never infer authority from source declarations. |
| C9 | Resource accounting and isolation | Interpreter-only budget today; v1 open | Define portable cost/fuel semantics, memory accounting units, host-enforced CPU/wall-clock/memory limits, cancellation safe points, and OS isolation boundary. Demonstrate equivalent limit outcomes across implementations; keep sandbox claims separate from language validation. |
| C10 | Determinism and reproducibility tiers | Proposed taxonomy | Define pure/environment/seeded/nondeterministic operation contracts, environment capture, scheduling and floating-point constraints, and what a receipt can attest. Test repeated execution and environment drift. |
| C11 | Operation registry and extension/version model | Closed v0.1 registry; v1 open | Define namespace ownership, semantic versioning, schema evolution, deprecation, extension discovery, and backend capability negotiation. Unknown operations/versions remain fail-closed. |
| C12 | Concurrency and observable ordering | Open | Decide whether/when concurrency is in Core, memory model requirements, effect ordering, deterministic scheduling guarantees, race semantics, and cancellation. Do not assume sequential semantics generalize. |
| C13 | Backend conformance and independent implementation | Required gate, not yet satisfied for v1 | Define normative vectors and unsupported behavior; implement a second independent verifier/runtime without sharing semantic helper code. Require cross-language agreement on valid, invalid, boundary, and adversarial programs before v1 freeze. |
| C14 | ABI, FFI, and host integration | Deferred pending Core contracts | Define calling convention, data layout, ownership transfer, error mapping, capability handoff, version compatibility, and host trust boundary. Test at least two host languages and one non-Python implementation. |

## Evidence already available (limited scope)

- The current v0.1 implementation has closed module/graph/node schemas and a fixed operation registry in `src/nova/core.py`.
- v0.1 loop behavior is specified in `src/nova/loops.py`; conditional behavior is in `src/nova/regions.py`. These are experimental subsets, not the general Core v1 region model.
- `docs/RFC-CONTROL-FLOW-001.md` is a draft for structured regions and pre-test loops. It explicitly leaves functions, recursion, serialization, memory, concurrency, and ABI out of scope.
- `docs/support-matrix.md` documents current backend differences, including WASM's restricted scalar subset and interpreter-only execution budget.
- `docs/THREAT_MODEL.md` and `docs/PROOF-ARTIFACTS-001.md` distinguish reproducibility artifacts from sandbox guarantees and formal proof.
- `docs/DECISION_REGISTER.md` already defers compiler infrastructure and the memory model and keeps several architecture choices provisional.

These sources establish the open questions; they do not resolve them.

## Required decision record format

For each C1–C14 proposal, record:

1. Problem statement and observable behavior that must be specified.
2. At least two viable alternatives, including the cost of doing nothing.
3. Compatibility impact on v0.1 and migration strategy.
4. Security, determinism, performance, portability, and implementation-cost analysis.
5. Normative examples and positive/negative/boundary/adversarial conformance vectors.
6. At least one independent implementation or oracle where applicable.
7. Accepted scope, deferred scope, reconsideration trigger, and reviewer sign-off.

## Freeze gate

Core v1 must not be called frozen until all decisions required for the declared v1 scope are accepted; the versioned serialization and error contract are stable; at least two independent implementations agree on the normative conformance suite; backend support profiles are published; resource and authority boundaries are enforceable and accurately described; and migration from v0.1 is tested. Features outside that declared scope remain explicitly deferred rather than being implied by a v1 label.
