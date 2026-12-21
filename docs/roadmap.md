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
- [x] Caller-supplied graph inputs (`core.input`, i32/bool/f64/f64[]) with fail-closed missing/unknown/mistyped checks; CLI `--input` and HTTP `inputs`.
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

## Track S — Science and verification (NOVA as a language for discovery)

**Honest framing.** A language does not make discoveries by itself. What a language *can* do is make the scientific
method first-class: a hypothesis is a value, the null model and significance level are fixed before the data is
touched, every random draw is reproducible from a seed, multiple comparisons are corrected by construction, and a
result carries the evidence needed to re-check it. "Proof" in this track means **reproducible, independently
re-checkable evidence** now, and **formal verification of the language's own semantics** later. It never means
"the hypothesis is true". Ideas borrowed from Rattle and other languages: [design-influences.md](design-influences.md).

**How this roadmap is maintained.** A stage is marked **Done** only when its exit criteria are met and backed by
code and tests; the same commit updates this file and both READMEs.

| Stage | Focus | State |
|---|---|---|
| S1 | Numeric foundation (f64, arrays, seeded RNG, exact sums) | **First slice done**; strings, wide ints, matrices open |
| S2 | Statistical inference operations | **Partly done** (permutation tests, p-adjust); bootstrap, effect sizes open |
| S3 | Receipts: content-addressed attestation and replay | **First slice done** |
| S4 | Contracts and units (requires/ensures, dimensional types) | Planned |
| S5 | The `experiment` construct and `Finding` | Planned |
| S6 | Signal and text operations; capability-gated file access | Planned |
| S7 | Verification and proof (properties, SMT, formal semantics) | Planned (asserts exist) |
| S8 | AI-assisted authoring with validator and replay as judges | Planned |
| S9 | Backends and performance (only after semantics freeze) | Planned |

### S1 — Numeric foundation

**Status: first slice implemented** (see `spec/NOVA-IR-v0.1.md` section 14).

- [x] `f64` and `f64[]` with a finite-only, correctly-rounded-only contract (no NaN/Inf, no transcendental functions).
- [x] Scalar arithmetic and comparison, array `len/get/append/sum/mean/var/std/min/max/dot`, Pearson correlation.
- [x] Exactly rounded, order-independent summation.
- [x] Deterministic RNG (SplitMix64) specified bit-exactly, with published reference vectors.
- [x] `core.bool.assert` contracts that fail closed.
- [x] Interpreter, Python backend, NOVA Text (`f64[]`, array constants), CLI `--input` floats/arrays, conformance fixtures.
- [ ] Unicode strings with a *versioned* Arabic normalization form (needed for text corpora such as Explorer's).
- [ ] Integers wider than i32 (i64/u64) as computable types.
- [ ] Matrices, and a documented decision on transcendental functions (exp/log/sin) and how to keep them reproducible.

**Exit criteria:** every operation has an exact contract and conformance fixtures; results are checked against
independent oracles (exact rational arithmetic, a separately written reference), not only against the interpreter.

### S2 — Statistical inference operations

- [x] Seeded two-sided permutation tests (correlation, mean difference) with the add-one p-value.
- [x] Multiple-comparison correction (Bonferroni, Benjamini-Hochberg).
- [ ] Bootstrap confidence intervals, effect sizes (Cohen's d, rank correlation), Fisher/chi-square tests.
- [ ] Explorer's structural permutation test expressed as a NOVA graph and run as a conformance target:
      Explorer (JavaScript) and NOVA must produce the same numbers for the same data and seed.
- [ ] Power and minimum-detectable-effect estimation, so a "null result" can be reported honestly.

**Exit criteria:** NOVA reproduces published reference results and Explorer's own computations bit-for-bit or within a documented tolerance.

### S3 — Receipts: content-addressed attestation and replay (idea: Nix, Unison, Rattle's stale-cache lesson)

A receipt is a small JSON document that records exactly what was run and what came out, so anyone can re-run it.

- [x] Canonical JSON and SHA-256 hashes of the module, the inputs and the outputs.
- [x] Receipt records the language/receipt version, graph name, limits, and the trusted base.
- [x] `nova --receipt FILE` writes a receipt; `nova --verify-receipt FILE` re-executes on **both** the interpreter
      and the Python backend and fails if either disagrees with the recorded outputs or hashes.
- [ ] Receipts for multi-graph experiments and for effectful runs (record the capability grants as trusted assumptions).
- [ ] Signed receipts (optional, free, no new accounts: local keys only).
- [ ] Explorer stores a receipt with every NOVA-OBS observation.

**Exit criteria:** a receipt produced on one machine verifies on another; any change to module, inputs, outputs or
limits is detected; tampering tests exist.

### S4 — Contracts and units (idea: Rattle `requires`/`ensures`, SPARK, Eiffel, F# units)

- [ ] Graph-level `require` (on inputs) and `ensure` (on outputs) declarations, checked before/after execution and
      listed in the receipt, so a weak contract is visible.
- [ ] Units of measure as types; adding metres to seconds is a validation error.
- [ ] Uncertainty as a type (value ± error propagated by specified rules).

**Exit criteria:** a violated contract stops execution with a precise message; a unit mismatch is caught before any run.

### S5 — The `experiment` construct (the heart of the language)

An experiment is a first-class value, not a script. Planned fields:

- a falsifiable **hypothesis** and an explicit **null model** (what would be true if there were no effect);
- a **preregistered** significance level, test, number of permutations, and seed, fixed before data is bound;
- **hashed data references**, so the exact data that produced a finding can be re-identified;
- a declared family of comparisons, with the correction applied by the language;
- a **Finding** with status `unreviewed | supported | refuted | inconclusive`, plus the evidence that justifies it.

Rules the language enforces (fail closed): no `supported` without a null model and a corrected p-value; no changing
alpha, test or data after seeing results (a change creates a *new* experiment, linked to the old one); no p-value
without the number of tests that were run.

- [ ] Experiment/Finding schema and validator.
- [ ] Executable archives: Explorer's NOVA-OBS observations become runnable graphs, and graphs export NOVA-OBS.
- [ ] Replay: anyone can re-run an experiment from its archive and obtain the identical Finding (builds on S3).

**Exit criteria:** an independent party can re-run a published experiment from its archive alone and get the identical result; attempts to p-hack are rejected by the validator, with tests.

### S6 — Signal and text operations

- [ ] FFT and filters, n-gram and frequency statistics for text and audio.
- [ ] File and audio access as capability-gated effects (`File.Read`, `Audio.Read`), never ambient authority.

### S7 — Verification and proof (idea: Lean/Coq kernel, Dafny/Why3, QuickCheck)

- [x] Contracts (`core.bool.assert`) that abort execution when violated.
- [ ] Property-based tests for every numeric operation (algebraic laws, invariances such as permutation invariance of sums).
- [ ] Differential testing against independent implementations (Explorer/JavaScript, exact rational arithmetic).
- [ ] Machine-checked semantics for the stable core (SMT/proof assistant) with a stated trusted computing base.
- [ ] Machine-checkable *proof objects* attached to findings (the exact evidence a verifier needs, not a claim of correctness).

### S8 — AI-assisted authoring

- [ ] A machine-readable catalog of experiment operations; language models propose experiments, the validator and
      experiment engine are the judges. Nothing a model proposes is accepted without validation and replay.

### S9 — Backends and performance

Only after the S1–S7 semantics are frozen; performance claims require reproducible benchmarks (see Stage 3).
