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

**Status: In progress.** The JSON loader and validator check graph structure, duplicate graph/node identifiers, supported operation versions, exact operation input names, types, constant value ranges, references, and dependency cycles. The test suite has been expanded to cover these rejection cases. A small NOVA Text parser (constants, implemented operations, graph outputs, line-numbered diagnostics) now lowers to the same JSON graph. Complete effect/capability validation remains outstanding.

- [x] JSON interchange loader.
- [x] Closed initial operation registry.
- [x] Graph/type/reference/cycle validation for the implemented subset.
- [x] Exact input-name and attribute checks for core operations.
- [x] Fixed-width integer constant range checks.
- [x] NOVA Text parser (v0.1 subset) with line-numbered diagnostics; capability/effect syntax not yet included.
- [x] Capability/effect declaration validation (first slice: one effect, authority match, ordering of conflicting effects). Delegation, scoping, and resources remain.
- [x] Initial data-driven conformance corpus (`conformance/`, runner `nova.conformance`); extend with every new operation or rule.
- [ ] Broader conformance corpus (more operations, property-based and differential tests).

**Exit criteria:** valid fixtures parse and validate; malformed types, missing dependencies, unknown operations, unsupported versions, unexpected inputs/attributes, and undeclared effects are rejected; diagnostics identify the failing node and reason; no program executes before validation succeeds.

## Stage 2 — Reference interpreter

**Status: In progress (small subset).** The interpreter executes constants, checked i32 arithmetic (including division and remainder), i32 comparisons, and boolean selection.

- [x] Initial interpreter operation subset.
- [x] Caller-supplied graph inputs (`core.input`, i32/bool) with fail-closed missing/unknown/mistyped checks; CLI `--input` and HTTP `inputs`.
- [x] Checked i32 arithmetic overflow behavior.
- [x] Separately named wrapping i32 arithmetic, full i32 comparisons, and bool logic operations.
- [ ] Explicit value/resource lifetime management.
- [ ] Defined cancellation and richer error propagation.
- [ ] Execution traces for debugging.
- [x] Capability checks at effect boundaries (first slice, fail closed; revocation checked per effect).
- [x] Validation-time resource limits (graph/node/identifier/capability counts) and hardened handling of hostile JSON/literals; execution-time CPU/memory limits remain.

**Exit criteria:** interpreter results match conformance fixtures; resource limits and authority checks are enforced; deterministic test runs produce specified results.

## Stage 3 — First native CPU backend

Baseline harness exists (`benchmarks/`, Python-only baselines; no C/C++/Rust baselines yet). Started (not native): `src/nova/pybackend.py` lowers the implemented subset to Python and is differentially tested against the interpreter and the conformance suite. Planned: lower a subset of the Core Graph to an existing native compiler/runtime, retain the interpreter as reference semantics, add backend conformance tests, and establish baselines against equivalent C, C++, Rust, and Python implementations where appropriate.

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
