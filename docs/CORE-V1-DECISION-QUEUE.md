# Core v1 semantic decision queue

**Status:** Maintainer accepted experimental directions on 2026-12-25. **No decision is frozen and no independent review has been completed.** See [Core v1 experimental ADRs](CORE-V1-EXPERIMENTAL-ADRS.md).  
**Snapshot:** 2026-12-25  
**Baseline:** v0.1 implementation at `main` commit `733d940fd7a5a10b87a61af9c09e6328c57ef67d`.  
**Parent design:** [Core v1 Semantic Design](CORE-V1-SEMANTIC-DESIGN.md).  
**Control-flow proposal:** [RFC-CONTROL-FLOW-001](RFC-CONTROL-FLOW-001.md).

This queue converts the current Core v1 blueprint into explicit decisions with evidence and acceptance tests. It deliberately separates v0.1 behavior from candidate v1 semantics. `ACCEPTED-EXPERIMENTAL` means a direction is approved for prototyping and incremental implementation; it is not a freeze and does not satisfy the S0-1 freeze gate.

## Decision queue

| ID | Decision area | Current state | Required decision / evidence |
|---|---|---|---|
| C1 | Canonical module identity and serialization | ACCEPTED-EXPERIMENTAL (ADR-0014): strict canonical JSON first; binary deferred | Define canonical field ordering/encoding, duplicate-key behavior, numeric representation, Unicode normalization policy, hash scope, and version binding. Compare canonical JSON and a versioned binary encoding using cross-language golden vectors. |
| C2 | Stable identifiers and source locations | ACCEPTED-EXPERIMENTAL (ADR-0015): explicit names + deterministic paths/spans | Define module/graph/region/node/operation identity, uniqueness scope, generated identifiers, source spans, macro-expansion provenance, and diagnostic mapping. Test deterministic builds and source-map round trips. |
| C3 | Type universe and conversions | ACCEPTED-EXPERIMENTAL (ADR-0016): staged expansion + Unicode strings with exported Arabic normalization; units/uncertainty as library layer | Specify integer widths/signedness, float formats/rounding/NaN/infinity/subnormals, arrays/tensors/records/unions, shape rules, explicit conversions, overflow, and serialization. Require boundary vectors and independent numeric oracles. |
| C4 | Structured control flow and region semantics | ACCEPTED-EXPERIMENTAL (ADR-0017): draft structured-region direction, preserving v0.1 loop/region meanings | Review structured regions, typed parameters/yields, branch selection, loop condition order, state updates, termination, cancellation, and region ownership. Preserve v0.1 `core.loop.fold` and `core.region.if` meanings. Require adversarial scope/type/cycle/limit tests and cross-backend vectors. |
| C5 | Functions, modules, imports, and recursion | ACCEPTED-EXPERIMENTAL (ADR-0018): explicit module interfaces, no recursion initially | Define function signatures, calls, module linking, symbol visibility, recursion policy, stack/resource behavior, and ABI boundaries. Test mutual references, cycles, version conflicts, and deterministic linking. |
| C6 | Error taxonomy and diagnostics | ACCEPTED-EXPERIMENTAL (ADR-0019): stable machine-readable codes, non-normative messages | Define stable machine-readable error codes/categories and payloads for validation, execution, unsupported backend, capability, cancellation, resource exhaustion, and partial effects. Human messages remain non-normative. Test cross-implementation error equivalence. |
| C7 | Memory, ownership, aliasing, and lifetime | ACCEPTED-EXPERIMENTAL (ADR-0020): immutable values with graph/region-scoped arenas and deterministic release; supersedes the deferred direction in ADR-0008 only for prototyping | Compare ownership/borrowing, arenas/regions, reference counting, tracing GC, and explicit allocation against representative numeric, graph, FFI, and systems workloads. Define cleanup on success, error, cancellation, and host failure. |
| C8 | Effects, capabilities, and authority lifecycle | ACCEPTED-EXPERIMENTAL (ADR-0021): explicit host-granted capabilities with scope/expiry/revocation/delegation | Define capability identity, host grants, scope, expiry, revocation, delegation, effect ordering, and partial external effects. Include confused-deputy and revocation-race tests; never infer authority from source declarations. |
| C9 | Resource accounting and isolation | ACCEPTED-EXPERIMENTAL (ADR-0022): portable symbolic accounting + host limits + separate OS isolation boundary | Define portable cost/fuel semantics, memory accounting units, host-enforced CPU/wall-clock/memory limits, cancellation safe points, and OS isolation boundary. Demonstrate equivalent limit outcomes across implementations; keep sandbox claims separate from language validation. |
| C10 | Determinism and reproducibility tiers | ACCEPTED-EXPERIMENTAL (ADR-0023): pure/seeded/environment/nondeterministic tiers, receipt records tier | Define pure/environment/seeded/nondeterministic operation contracts, environment capture, scheduling and floating-point constraints, and what a receipt can attest. Test repeated execution and environment drift. |
| C11 | Operation registry and extension/version model | ACCEPTED-EXPERIMENTAL (ADR-0024): extensible namespaced registry, semantic versions, capability negotiation, fail-closed | Define namespace ownership, semantic versioning, schema evolution, deprecation, extension discovery, and backend capability negotiation. Unknown operations/versions remain fail-closed. |
| C12 | Concurrency and observable ordering | ACCEPTED-EXPERIMENTAL (ADR-0025): Core v1 stays sequential; concurrency deferred | Decide whether/when concurrency is in Core, memory model requirements, effect ordering, deterministic scheduling guarantees, race semantics, and cancellation. Do not assume sequential semantics generalize. |
| C13 | Backend conformance and independent implementation | ACCEPTED-EXPERIMENTAL requirement (ADR-0026); **not yet satisfied** | Define normative vectors and unsupported behavior; implement a second independent verifier/runtime without sharing semantic helper code. Require cross-language agreement on valid, invalid, boundary, and adversarial programs before v1 freeze. |
| C14 | ABI, FFI, and host integration | ACCEPTED-EXPERIMENTAL (ADR-0027): frozen ABI/FFI kept out of initial v1 scope | Define calling convention, data layout, ownership transfer, error mapping, capability handoff, version compatibility, and host trust boundary. Test at least two host languages and one non-Python implementation. |

## Evidence already available (limited scope)

- The current v0.1 implementation has closed module/graph/node schemas and a fixed operation registry in `src/nova/core.py`.
- v0.1 loop behavior is specified in `src/nova/loops.py`; conditional behavior is in `src/nova/regions.py`. These are experimental subsets, not the general Core v1 region model.
- `docs/RFC-CONTROL-FLOW-001.md` is a draft for structured regions and pre-test loops. It explicitly leaves functions, recursion, serialization, memory, concurrency, and ABI out of scope.
- `docs/support-matrix.md` documents current backend differences, including WASM's restricted scalar subset and interpreter-only execution budget.
- `docs/THREAT_MODEL.md` and `docs/PROOF-ARTIFACTS-001.md` distinguish reproducibility artifacts from sandbox guarantees and formal proof.
- `docs/DECISION_REGISTER.md` already defers compiler infrastructure and the memory model and keeps several architecture choices provisional.

These sources establish the open questions; the experimental ADRs record directions only, not frozen resolution.

## Related decisions outside C1–C14

- Transcendental functions: experimental library-only policy (ADR-0028).
- Fisher/chi-square and additional bootstrap APIs: experimental direction (ADR-0029).
- Power/MDE: experimental seeded simulation (ADR-0030).
- Receipt trusted-base metadata: experimental v0.3 direction (ADR-0031).
- Model proposals: experimental manual JSON policy (ADR-0032).
- Explorer/MDM1.org coordination contract: preparation only; no MDM1.org edit before owner approval (ADR-0033).
- Optional signatures and proof assistant/SMT: `DEFERRED` (ADR-0034, ADR-0035).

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
