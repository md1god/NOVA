# NOVA Roadmap

**Current status:** Stage 1 — core prototype (in progress)  
**Version:** v0.1 draft  
**Important:** Roadmap items are plans, not claims of completed implementation.

## Guiding rule

Each stage must produce a runnable or reviewable artifact and pass explicit acceptance criteria before the next stage is treated as complete. Prefer a small correct core over a large collection of vague high-level commands.

## Stage 0 — Define the execution contract

**Status: In progress.** Architecture/specification documents and a minimal Python reference implementation now exist.

Deliverables:
- [x] State project goal and non-goals.
- [x] Describe layered architecture.
- [x] Draft a typed graph execution model.
- [x] Define initial type, effect, capability, and backend concepts.
- [x] Add an illustrative example.
- [ ] Review and freeze v0.1 core semantics.
- [ ] Specify exact control-flow, memory, error, and serialization rules.

Exit criteria:
- Two independent implementers can interpret the specification consistently.
- Every core operation has precise inputs, outputs, effects, and failure behavior.
- Ambiguities are resolved or explicitly marked out of scope.

## Stage 1 — Core representation and validator

**Status: In progress.** A JSON interchange loader, graph/type/reference/cycle validator, operation registry, and six initial unit tests have been added. The NOVA Text parser, complete effect/capability validation, and broader conformance corpus remain outstanding.

Planned deliverables:
- Versioned in-memory graph data model.
- NOVA Text parser with useful diagnostics.
- Operation registry with stable identifiers and semantic versions.
- Type checker and graph validator.
- Capability/effect declaration validation.
- Positive and negative conformance corpus.

Acceptance criteria:
- Valid fixtures parse and validate.
- Invalid types, missing dependencies, unknown operations, unsupported versions, and undeclared effects are rejected.
- Diagnostics identify the failing node and reason.
- No program is executed before validation succeeds.

## Stage 2 — Reference interpreter

**Status: In progress (minimal subset).** The reference interpreter currently executes constants, checked i32 arithmetic, i32 comparisons, and boolean selection. Resource isolation, general memory management, cancellation, and richer error semantics remain outstanding.

Planned deliverables:
- Interpreter for the initial core operation set.
- Explicit value and resource lifetime management.
- Defined error propagation and cancellation.
- Deterministic test mode for operations that promise determinism.
- Execution traces for debugging.

Acceptance criteria:
- Interpreter results match specification fixtures.
- Resource limits are enforced.
- Invalid capability use is rejected at the effect boundary.
- Repeated deterministic test runs produce the specified results.

## Stage 3 — First native CPU backend

Planned deliverables:
- Lower a subset of the Core Graph to an existing native compiler/runtime.
- Keep the interpreter as reference semantics.
- Backend conformance tests.
- Baseline benchmarks against equivalent C, C++, Rust, and Python implementations where appropriate.

Acceptance criteria:
- Backend and interpreter agree on supported conformance tests.
- Unsupported operations fail explicitly.
- Benchmarks disclose workload, compiler flags, hardware, warm-up, and variance.
- No performance superiority is claimed without reproducible evidence.

## Stage 4 — Scheduling and parallel execution

Planned deliverables:
- Dependency-aware scheduler.
- Safe parallel execution for independent pure operations.
- Explicit synchronization for conflicting effects.
- CPU task-parallel experiments.
- GPU lowering experiment for tensor/data-parallel workloads.

Acceptance criteria:
- Race and ordering tests pass.
- Results respect the specified determinism contract.
- Performance is compared with established task and tensor runtimes.

## Stage 5 — AI authoring and compact representation

Planned deliverables:
- Machine-readable operation catalog.
- Constrained generation interface.
- Validation feedback loop.
- Canonical serialization and compact encoding experiment.
- Token-count and authoring-effort benchmarks.

Acceptance criteria:
- Generated programs are accepted only after validation.
- Unknown operations are rejected, never guessed.
- Compare token counts, repair attempts, validity rates, and task success against code-generation baselines.
- Compactness is measured separately from runtime speed.

## Stage 6 — Security and formal semantics

Planned deliverables:
- Threat model and capability audit.
- Memory isolation tests.
- Fuzzing for parser, validator, serializer, and runtime.
- Formal semantics for the stable core.
- Proof or model-checking experiments for selected invariants.

Acceptance criteria:
- Threat model maps each risk to a mitigation and test.
- Fuzzing corpus and findings are tracked.
- Any formal guarantee states assumptions and trusted computing base.
- No blanket "bug-free" or "fully secure" claims.

## Stage 7 — Hardware architecture research

**Conditional research stage — not a commitment to build a chip.**

Planned deliverables:
- Profile real workloads to find backend/runtime overheads.
- Identify operations that are frequent, expensive, and stable enough for hardware support.
- Propose an optional NOVA-oriented instruction extension or accelerator.
- Simulate area, power, latency, throughput, and memory behavior where tools permit.

Acceptance criteria:
- Hardware features address measured bottlenecks.
- Compare against optimized software on current hardware.
- Document compatibility, implementation cost, and failure modes.
- Proceed only if evidence justifies specialized hardware.

## First implementation milestone

The initial code milestone is partially implemented. The current prototype provides a JSON graph loader, a topological validator, a small operation registry, an interpreter, a CLI, and unit tests. The remaining work is to broaden conformance coverage and add a proper NOVA Text parser.

The next code milestone should remain intentionally small:

1. A parser for a tiny NOVA Text subset.
2. A graph representation with typed values and dependencies.
3. A validator that rejects malformed graphs.
4. A reference interpreter for constants, integer arithmetic, comparisons, and selection.
5. Tests for valid and invalid programs.

Do not start with games, operating systems, or GPU execution. Those workloads are useful later, but they make it difficult to isolate whether the core model is sound.

## Status tracking

Update this document whenever a stage changes:
- Not started
- In progress
- Blocked
- Complete (only when acceptance criteria pass)

A documentation checklist is not evidence that implementation is complete.
