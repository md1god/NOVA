# NOVA Roadmap

**Current status:** Stage 1 — core representation and validator (in progress)  
**Version:** v0.1 draft  
**Project overview:** [Arabic README](../README.ar.md)  
**Important:** Roadmap items are plans, not claims of completed implementation.

## Guiding rule

Each stage must produce a runnable or reviewable artifact and pass explicit acceptance criteria before the next stage is treated as complete. Prefer a small correct core over a large collection of vague high-level commands.

## Stage 0 — Define the execution contract

**Status: In progress.** Architecture/specification documents and a minimal Python reference implementation exist.

- [x] State project goal and non-goals.
- [x] Describe layered architecture.
- [x] Draft a typed graph execution model.
- [x] Define initial type, effect, capability, and backend concepts.
- [x] Add illustrative examples.
- [ ] Review and freeze v0.1 core semantics.
- [ ] Specify exact control-flow, memory, error, and serialization rules.

**Exit criteria:** independent implementers can interpret the spec consistently; each core operation has precise inputs, outputs, effects, and failure behavior; ambiguities are resolved or explicitly out of scope.

## Stage 1 — Core representation and validator

**Status: In progress.** The JSON loader and validator check graph structure, duplicate graph/node identifiers, supported operation versions, exact operation input names, types, constant value ranges, references, and dependency cycles. The test suite has been expanded to cover these rejection cases. The NOVA Text parser and complete effect/capability validation remain outstanding.

- [x] JSON interchange loader.
- [x] Closed initial operation registry.
- [x] Graph/type/reference/cycle validation for the implemented subset.
- [x] Exact input-name and attribute checks for core operations.
- [x] Fixed-width integer constant range checks.
- [ ] NOVA Text parser with useful diagnostics.
- [ ] Capability/effect declaration validation.
- [ ] Broader positive and negative conformance corpus.

**Exit criteria:** valid fixtures parse and validate; malformed types, missing dependencies, unknown operations, unsupported versions, unexpected inputs/attributes, and undeclared effects are rejected; diagnostics identify the failing node and reason; no program executes before validation succeeds.

## Stage 2 — Reference interpreter

**Status: In progress (small subset).** The interpreter executes constants, checked i32 arithmetic, i32 comparisons, and boolean selection.

- [x] Initial interpreter operation subset.
- [x] Checked i32 arithmetic overflow behavior.
- [ ] Explicit value/resource lifetime management.
- [ ] Defined cancellation and richer error propagation.
- [ ] Execution traces for debugging.
- [ ] Resource limits and capability checks at effect boundaries.

**Exit criteria:** interpreter results match conformance fixtures; resource limits and authority checks are enforced; deterministic test runs produce specified results.

## Stage 3 — First native CPU backend

Planned: lower a subset of the Core Graph to an existing native compiler/runtime, retain the interpreter as reference semantics, add backend conformance tests, and establish baselines against equivalent C, C++, Rust, and Python implementations where appropriate.

**Exit criteria:** backend and interpreter agree on conformance tests; unsupported operations fail explicitly; benchmarks disclose workload, compiler flags, hardware, warm-up, and variance. No performance superiority is claimed without reproducible evidence.

## Stage 4 — Scheduling and parallel execution

Planned: dependency-aware scheduling, safe parallel execution for independent pure operations, synchronization for conflicting effects, CPU task-parallel experiments, and a GPU lowering experiment for tensor/data-parallel workloads.

**Exit criteria:** race and ordering tests pass; results respect the determinism contract; performance is compared with established task and tensor runtimes.

## Stage 5 — AI authoring and compact representation

Planned: machine-readable operation catalog, constrained generation and validation feedback, canonical serialization, compact encoding experiments, and token-count/authoring-effort benchmarks.

**Exit criteria:** generated programs are accepted only after validation; unknown operations are rejected; token counts, repair attempts, validity rates, and task success are compared against code-generation baselines. Compactness is measured separately from runtime speed.

## Stage 6 — Security and formal semantics

Planned: threat model, capability audit, memory isolation tests, fuzzing, formal semantics for the stable core, and proof/model-checking experiments for selected invariants.

**Exit criteria:** risks map to mitigations and tests; findings are tracked; formal guarantees state assumptions and trusted computing base. No blanket "bug-free" or "fully secure" claims.

## Stage 7 — Hardware architecture research

**Conditional research stage — not a commitment to build a chip.**

Planned: profile real workloads, identify operations stable and frequent enough for hardware support, propose an optional NOVA-oriented instruction extension or accelerator, and simulate area, power, latency, throughput, and memory behavior where tools permit.

**Exit criteria:** hardware features address measured bottlenecks; compare against optimized software on current hardware; document compatibility and implementation cost. Proceed only if evidence justifies specialized hardware.

## Explorer observation interoperability

**Status: In progress — Explorer-side persistence and export adapter implemented; NOVA-side reader not implemented.**

- [x] Define the experimental `NOVA-OBS/0.1` and `NOVA-OBS-ARCHIVE/0.1` envelope.
- [x] Connect Explorer's multi-model discovery and acoustic measurement runs to per-project archive storage.
- [x] Keep raw observations, derived measurements, hypotheses, and provenance separate.
- [ ] Add a NOVA-side archive reader with strict schema, size, and provenance validation.
- [ ] Add round-trip fixtures exported by Explorer and validated by NOVA.
- [ ] Only then consider typed stream/tensor operations for analysis; do not imply that numeric payloads carry universal meaning.

**Exit criteria:** NOVA reads and validates Explorer archives without losing source values or provenance; malformed, oversized, or ambiguous records fail explicitly. The archive remains distinct from executable NOVA-IR until a separate typed operation contract is specified.

## Immediate next milestone

1. Add a real parser for a deliberately small NOVA Text grammar.
2. Define parser diagnostics and source locations.
3. Compile parsed syntax into the existing Core Graph rather than creating a second execution model.
4. Add parser fixtures for valid and invalid programs.
5. Keep effect/capability enforcement marked as unimplemented until executable checks and tests exist.

Do not start with games, operating systems, or GPU execution. Those workloads are useful later, but they make it difficult to isolate whether the core model is sound.

## Status tracking

Use only: Not started, In progress, Blocked, or Complete (only when acceptance criteria pass).

Update this document whenever implementation status changes. A documentation checklist is not evidence that implementation is complete.
