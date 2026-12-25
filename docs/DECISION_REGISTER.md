# NOVA Architecture Decision Register

**Status:** Initial register; entries marked PROVISIONAL are research directions, not frozen architecture.  
**Last updated:** 2026-12-25  
**Canonical roadmap:** [Universal Roadmap](ROADMAP-UNIVERSAL.md)  
**Baseline audit:** [Stage 0 Audit](AUDIT-BASELINE.md)  
**Experimental Core v1 decisions:** [Core v1 experimental ADRs](CORE-V1-EXPERIMENTAL-ADRS.md)

## Decision process

Every significant decision records: ID, status, context, alternatives, evidence, consequences, risks, validation plan, and reconsideration trigger. A proposal is not an accepted decision merely because it appears in the roadmap.

Statuses:
- **PROVISIONAL** — preferred direction pending prototypes and review.
- **ACCEPTED-EXPERIMENTAL** — maintainer accepted a direction for prototyping and incremental implementation; **not frozen and not independently reviewed**. Used by the 2026-12-25 Core v1 decisions; does not satisfy the freeze gate.
- **ACCEPTED** — approved for the stated scope and version.
- **REJECTED** — deliberately not selected, with rationale.
- **DEFERRED** — insufficient evidence or prerequisites.
- **SUPERSEDED** — replaced by a later decision.

## NOVA-ADR-0001 — Preserve the existing v0.1 implementation

**Status:** ACCEPTED  
**Decision:** Preserve the current validator, interpreter, NOVA Text subset, Python lowering experiment, receipts, browser verifier, conformance corpus, and scientific track. Expand incrementally; no wholesale rewrite.

**Rationale:** These components provide executable semantics and test evidence. Rewriting before a stable replacement exists would discard the current reference baseline.

**Consequences:** New semantics need compatibility rules and conformance fixtures. Experimental components may later be replaced only with migration and differential evidence.

## NOVA-ADR-0002 — Python is a reference/tooling language, not NOVA's normative identity

**Status:** PROVISIONAL  
**Decision:** Continue using Python for the reference interpreter, scientific tooling, test orchestration, and early experiments. Define NOVA semantics independently of Python. Build a native compiler/runtime after the Core contract and representative workloads stabilize.

**Alternatives:** Make Python the permanent execution model; rewrite immediately in Rust or C++; choose LLVM/MLIR/Cranelift immediately.

**Why not decide yet:** The current graph subset is too narrow to benchmark compiler infrastructure fairly. A premature rewrite would couple language semantics to implementation details.

**Validation:** Define representative CLI, numeric, control-flow, memory, and systems workloads; prototype backends against the same semantic and conformance suite.

**Reconsider when:** Core v1 semantics and workload corpus are stable.

## NOVA-ADR-0003 — One normative semantic Core, multiple authoring surfaces

**Status:** PROVISIONAL  
**Decision:** Human-readable NOVA source, structured agent output, serialized graphs, and domain-specific authoring surfaces must lower to one versioned semantic Core.

**Rationale:** Multiple syntaxes should not create multiple meanings. The Core is the interoperability contract.

**Risks:** The Core can become over-generalized or too large. Keep the trusted semantic base small and use explicit extension/version mechanisms.

**Validation:** Two independently implemented front ends must produce equivalent Core for shared test programs.

## NOVA-ADR-0004 — Fail closed on unknown semantics

**Status:** ACCEPTED for v0.1; proposed as a universal invariant  
**Decision:** Unknown operation IDs/versions, fields, types, effects, or unsupported backend behavior must be rejected or reported unsupported. Never guess semantics or silently ignore unknown meaning-bearing data.

**Evidence:** Existing closed-schema validation and browser-verifier behavior.

**Validation:** Negative fixtures for every schema layer and backend.

## NOVA-ADR-0005 — Reproducibility, runtime contracts, and formal proof are separate guarantees

**Status:** ACCEPTED  
**Decision:** Label execution reproducibility, contract verdicts, independent replication, and machine-checked proof separately. A receipt does not prove a hypothesis or universal correctness.

**Evidence:** Current receipt and threat-model semantics.

**Consequences:** UI, CLI, protocol, and reports must not collapse these labels into a generic "verified" claim.

## NOVA-ADR-0006 — Capabilities are explicit authority, not names in source

**Status:** ACCEPTED for the current narrow effect model; broader model PROVISIONAL  
**Decision:** Programs may request capabilities, but only the host grants authority. Runtime effect boundaries must check scope. A graph declaration never grants access by itself.

**Risks:** The current model is not a general sandbox and lacks complete OS-level enforcement.

**Validation:** Revocation, scope, confused-deputy, effect-ordering, and host-isolation tests.

## NOVA-ADR-0007 — Native compiler infrastructure selection is evidence-gated

**Status:** DEFERRED  
**Candidates:** LLVM, MLIR, Cranelift, and a small direct backend for constrained targets.

**Decision:** No infrastructure is selected yet. Build comparable prototypes after Core semantics and workload corpus are defined.

**Evaluation dimensions:** semantic fit, compile time, generated code quality, debug information, target coverage, safety, portability, binary size, maintenance cost, ecosystem maturity, and independent conformance.

## NOVA-ADR-0008 — Memory and ownership model is not yet selected

**Status:** DEFERRED (2026-12-25 update: a prototype direction — immutable values with graph/region-scoped arenas and deterministic release — is now `ACCEPTED-EXPERIMENTAL` in NOVA-ADR-0020; the model is still not frozen)
**Candidates to evaluate:** ownership/borrowing, regions/arenas, reference counting, tracing garbage collection, explicit allocation, and carefully scoped unsafe operations.

**Decision:** Do not copy Rust, C, or a GC language wholesale. Specify observable memory semantics and safety goals, prototype representative cases, and choose a coherent model.

**Validation:** aliasing, lifetime, concurrency, FFI, resource cleanup, and adversarial tests.

## NOVA-ADR-0009 — Agent interoperability must be provider-neutral

**Status:** PROVISIONAL  
**Decision:** Define a public schema/protocol for source, Core, capability negotiation, diagnostics, test results, receipts, proof artifacts, provenance, and review handoffs. Provider-specific adapters must not alter Core semantics.

**Security:** Least privilege, scoped credentials, isolated workspaces, human approval for protected actions, and auditable provenance.

**Validation:** Independent agents/providers exchange and validate the same artifacts without relying on shared hidden prompt state.

## NOVA-ADR-0010 — A custom processor is not a prerequisite

**Status:** ACCEPTED as project strategy  
**Decision:** Target existing CPUs, WebAssembly, and GPUs first. Consider a custom ISA or accelerator only after representative workloads demonstrate a material unmet need.

**Rationale:** A new processor adds fabrication/toolchain/verification complexity and is not required to establish a portable language or semantic architecture.

## NOVA-ADR-0011 — Preserve explicit loop state while allowing unchanged-state carry-forward

**Status:** ACCEPTED for the experimental v0.1 `core.loop.fold` extension.

**Decision:** A loop body must always expose `continue: bool`. It may expose `next_<state>` for any subset of the declared loop-state variables. A state variable without a corresponding next-state output retains its current value. Unknown next-state names, missing `continue`, and wrong output types remain validation errors.

**Rationale:** Requiring a redundant identity output for every state variable makes loops unnecessarily verbose and caused avoidable authoring failures. Carry-forward is deterministic, preserves the explicit loop-state signature, and does not introduce implicit variables or implicit type conversions.

**Compatibility:** Existing programs that output every `next_<state>` remain valid and retain their behavior. The change is additive. The reference interpreter, Python backend, browser verifier, and WASM backend must implement the same rule before it is described as supported.

**Evidence required:** Regression coverage for changed and unchanged state, invalid state names, and cross-executor agreement. This decision does not alter the body-first `core.loop.fold` evaluation order or the separate Core v1 pre-test-loop proposal.

## NOVA-ADR-0012 — Separate proof artifacts from runtime and reproducibility evidence

**Status:** PROVISIONAL for the evidence vocabulary; DEFERRED for the proof language, artifact encoding, and checker.

**Decision direction:** Keep static validation, finite tests, runtime contract checks, receipt reproduction, independent replication, formal proof, and compiler refinement as separate evidence classes. A future formal proof must bind an exact typed proposition, canonical Core digest, semantic versions, assumptions, proof object, checker identity, and trusted-base declaration. AI agents and solvers may produce candidate proof artifacts but cannot certify them.

**Compatibility:** Do not change receipt formats 0.1/0.2 or reinterpret their current `verified` result. Current receipts remain reproducibility evidence; a runtime `ensure` remains a verdict for one run.

**Rationale:** Proof-oriented systems such as Rattle show the value of explicit proof obligations and trusted-base accounting. NOVA must avoid importing their claims without the checker, semantics, and assumptions needed to justify them.

**Deferred choices:** No proof assistant, solver, proof-term format, kernel, or compiler backend is selected. Lean/AnTT and externally checkable solver certificates remain candidates for research only.

**Acceptance evidence:** A small independent checker, closed proposition/envelope schemas, positive and negative proof fixtures, stale-artifact rejection, explicit assumption reporting, and independent review.

## NOVA-ADR-0013 — Prototype lazy pure conditional regions as a separate v0.1 extension

**Status:** PROVISIONAL; the bounded v0.1 conditional prototype is implemented across the interpreter, Python backend, browser verifier, and a partial WASM subset. The separate general Core v1 control-flow model remains unaccepted.

**Decision direction:** Add `core.region.if` as a narrow, additive experiment. A conditional node names `then` and `else` graphs, passes an explicit scalar input signature, and returns one scalar `value`. Both regions are validated before execution, but only the selected region is evaluated.

**Purity and scope:** Region graphs may not declare capabilities, runtime contracts, or effects; may not contain arrays or nested loops; may not capture parent values implicitly; and must have exactly matching input names/types and one same-typed result. Pure nested `core.region.if` is permitted to a maximum depth of 16; recursive region-graph references are rejected. This is not the general Core v1 region model.

**Compatibility:** Existing `core.bool.select` remains eager and unchanged. Existing `core.loop.fold` remains body-first and unchanged. WASM lowers only pure `bool`/`i32`/`i64` branches lazily, including nested branches and branches inside bounded loop bodies; unsupported branch types and effects remain fail-closed.

**Rationale:** An eager value select is not a substitute for control flow: both input values are already computed in the DAG and an unchosen computation can fail. Explicit regions permit static checking of both branches while evaluating only the chosen branch.

**Evidence required:** Interpreter, Python backend, and browser receipt verifier must agree on both branch choices, an error confined to the unselected branch, selected-branch error propagation, malformed unselected-branch rejection, result-type mismatches, and resource accounting. A failed or unsupported backend must never claim reproduction.

## Open decisions

The 2026-12-25 decisions in [Core v1 experimental ADRs](CORE-V1-EXPERIMENTAL-ADRS.md) settle prototype directions for C1–C14 and several non-C items as `ACCEPTED-EXPERIMENTAL`. They are **not frozen**, have **not** received independent review, and do **not** close S0-1. Still open or deferred:

- Freeze and independent review of the experimental C1–C14 directions.
- Independent second verifier/runtime and normative cross-language conformance evidence (C13).
- Optional authorship signatures (deferred 2026-12-25).
- Formal proof assistant/SMT selection, trusted kernel, and supported theorem classes (deferred 2026-12-25).
- Any change in the MDM1.org repository (owner approval required; contract preparation is tracked in NOVA).
- Package identity, dependency resolution, and supply-chain trust.
- ABI/FFI details after types, memory, and effects stabilize (C14).
