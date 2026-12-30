# NOVA v0.1 Technical Roadmap Notes (Historical Detail)

**Strategic authority:** [NOVA Universal Language & Machine Architecture Roadmap](ROADMAP-UNIVERSAL.md).  
**Repository overview:** [README](../README.md).  
**Purpose of this file:** preserve the detailed technical notes and historical implementation sequencing for the current v0.1 prototype and Track S. It is not the master plan for NOVA's full language, SDK, ecosystem, and product targets. If a strategic direction differs, the universal roadmap governs; actual implementation status is determined by code, tests, support matrix, and [FINDINGS.md](../FINDINGS.md).

<div dir="rtl" lang="ar">

# ملاحظات خارطة الطريق التقنية لـ NOVA v0.1

**المرجع الاستراتيجي:** [خارطة طريق NOVA الشاملة](ROADMAP-UNIVERSAL.md).  
**نظرة عامة:** [README](../README.md).  
**الغرض من هذا الملف:** الاحتفاظ بالتفاصيل التقنية التاريخية وتسلسل تنفيذ النموذج التجريبي v0.1 والمسار العلمي Track S. لم يعد هذا الملف الخطة الرئيسية لجميع أهداف اللغة وبيئة التطوير والمكتبات والتطبيقات. عند اختلاف الاتجاه الاستراتيجي، تكون الخارطة الشاملة هي المرجع؛ أما حالة التنفيذ الفعلية فتحددها الشيفرة والاختبارات ومصفوفة الدعم و[FINDINGS.md](../FINDINGS.md).

</div>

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

**Status: In progress.** The JSON loader and validator check graph structure, duplicate graph/node identifiers, supported operation versions, exact operation input names, types, constant value ranges, references, and dependency cycles. The test suite has been expanded to cover these rejection cases. A small NOVA Text parser (constants, inputs, implemented operations, graph outputs, contracts, capability declarations, effect bindings, bounded compile-time repeat unrolling, and line-numbered diagnostics) lowers to the same Core Graph. Effect/capability validation exists for a narrow first slice; delegation, resource scoping, richer effect composition, and a complete authority lifecycle remain outstanding.

- [x] JSON interchange loader.
- [x] Closed initial operation registry.
- [x] Graph/type/reference/cycle validation for the implemented subset.
- [x] Exact input-name and attribute checks for core operations.
- [x] Fixed-width integer constant range checks.
- [x] NOVA Text parser (v0.1 subset) with line-numbered diagnostics, capability/effect syntax, contracts, inputs, and bounded compile-time repeat unrolling.
- [x] Capability/effect declaration validation (first slice: one effect, authority match, ordering of conflicting effects). Delegation, scoping, and resources remain.
- [x] Initial data-driven conformance corpus (`conformance/`, runner `nova.conformance`); extend with every new operation or rule.
- [ ] Broader conformance corpus (more operations, property-based and differential tests).

**Exit criteria:** valid fixtures parse and validate; malformed types, missing dependencies, unknown operations, unsupported versions, unexpected inputs/attributes, and undeclared effects are rejected; diagnostics identify the failing node and reason; no program executes before validation succeeds.

## Stage 2 — Reference interpreter

**Status: In progress (experimental operation subset).** The interpreter executes constants and inputs, checked/wrapping i32 arithmetic, comparisons and boolean operations, finite f64/f64[] operations, selected array/statistical operations, contracts, and a narrow capability-gated trace effect. The graph remains a constrained dataflow/DAG model; this is not general control flow or a complete language runtime.

- [x] Initial interpreter operation subset.
- [x] Caller-supplied graph inputs (`core.input`, i32/i64/u64/bool/f64/f64[]/str) with fail-closed missing/unknown/mistyped checks; CLI `--input` (the HTTP bridge was removed).
- [x] Checked i32 arithmetic overflow behavior.
- [x] Separately named wrapping i32 arithmetic, full i32 comparisons, and bool logic operations.
- [ ] Explicit value/resource lifetime management.
- [x] Structured error taxonomy and cancellation safe points (accepted experimental slice, PR #141 / S2-2): stable error code/category fields and an optional interpreter cancellation check that fails closed with `nova.cancellation.cancelled`; broader propagation/lifecycle semantics remain not frozen/complete.
- [x] Execution traces for debugging (`node_trace` / `--trace-nodes`, interpreter only; no backend trace parity yet).
- [x] Capability checks at effect boundaries (first slice, fail closed; revocation checked per effect).
- [x] Validation-time limits for selected graph/input dimensions and hardened handling of hostile JSON/literals.
- [x] Optional interpreter-only execution budgets: node steps and estimated work for selected operations (`--max-steps`, `--max-work`). These are not wall-clock or CPU-time limits and are not enforced by the Python backend or browser verifier.
- [x] Common cross-backend execution budgets, runtime memory limits, and OS-enforced sandboxing remain open.

**Exit criteria:** interpreter results match conformance fixtures; resource limits and authority checks are enforced; deterministic test runs produce specified results.

## Stage 3 — First native CPU backend

Baseline harness exists (`benchmarks/`, Python-only baselines; no C/C++/Rust baselines yet). Implemented (experimental subset): src/nova/native.py lowers scalar i32/bool Core graphs to C11 and invokes the host compiler; nova-conformance --backend native runs this subset through shared differential fixtures and counts unsupported features as skipped rather than passes. The interpreter remains the reference semantics. Planned: broaden native types/control flow, establish stable ABI/FFI and linker/debug support, and compare against equivalent C, C++, Rust, and Python implementations with reproducible workloads. No performance superiority is claimed without evidence.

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

**Status: In progress (partial).** The `NOVA-OBS/0.1` / `NOVA-OBS-ARCHIVE/0.1` envelope is defined and NOVA has a reader/bridge (`nova.obs.read_archive`, `nova.archive.execute_archive_graph` / `receipt_to_archive` / `replay_archive_execution`) with strict validation and tests. Explorer-side persistence/export and full end-to-end round-trip fixtures remain tracked separately.

- [x] Define the experimental `NOVA-OBS/0.1` and `NOVA-OBS-ARCHIVE/0.1` envelope.
- [x] Connect Explorer's multi-model discovery and acoustic measurement runs to per-project archive storage.
- [x] Keep raw observations, derived measurements, hypotheses, and provenance separate.
- [x] Add a NOVA-side archive reader with strict schema, size, and provenance validation (`src/nova/obs.py`, `tests/test_obs.py`, `tests/test_obs_resource_limits.py`).
- [x] Add NOVA-side archive execution/replay bridge and receipt-export round-trip tests (`src/nova/archive.py`, `tests/test_archive_bridge.py`).
- [ ] Add round-trip fixtures exported by Explorer and validated by NOVA (Explorer-side export fixture still needed).
- [ ] Only then consider typed stream/tensor operations for analysis; do not imply that numeric payloads carry universal meaning.

**Exit criteria:** NOVA reads and validates Explorer archives without losing source values or provenance; malformed, oversized, or ambiguous records fail explicitly. The archive remains distinct from executable NOVA-IR until a separate typed operation contract is specified.

## Immediate next milestone (historical; completed/superseded)

The original Stage 1 parser milestone below is completed in the current prototype; keep this section as history, not as the active next step.

1. [x] Add a real parser for a deliberately small NOVA Text grammar.
2. [x] Define parser diagnostics and source locations.
3. [x] Compile parsed syntax into the existing Core Graph rather than creating a second execution model.
4. [x] Add parser fixtures for valid and invalid programs.
5. [~] Keep effect/capability enforcement narrow and fail-closed until the full authority lifecycle is implemented (a first executable slice exists; delegation/scoping/resources remain).

For the active strategic plan and current priorities, use [ROADMAP-UNIVERSAL.md](ROADMAP-UNIVERSAL.md) and [ROADMAP-PROGRESS.md](ROADMAP-PROGRESS.md). Do not start with games, operating systems, or GPU execution before the core model is sound.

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

### S1 — Numeric foundation

**Status: first slice implemented** (see `spec/NOVA-IR-v0.1.md` section 14).

- [x] `f64` and `f64[]` with a finite-only, correctly-rounded-only contract (no NaN/Inf, no transcendental functions).
- [x] Scalar arithmetic and comparison, array `len/get/append/sum/mean/var/std/min/max/dot`, Pearson correlation.
- [x] Exactly rounded, order-independent summation.
- [x] Deterministic RNG (SplitMix64) specified bit-exactly, with published reference vectors.
- [x] `core.bool.assert` contracts that fail closed.
- [x] Interpreter, Python backend, NOVA Text (`f64[]`, array constants), CLI `--input` floats/arrays, conformance fixtures.
- [x] `str` type and versioned Arabic normalization `core.str.normalize_arabic.arabic_1` (accepted experimental slice; deterministic/pure, versioned `arabic_1` form for text corpora such as Explorer's; not a general string library or linguistic-completeness claim).
- [ ] Integers wider than i32 (i64/u64) as computable types; units of measure and uncertainty as types. Partial: `u64` computable type landed (constants/inputs, checked arithmetic, comparisons, explicit i64↔u64 checked casts; `tests/test_u64.py`, conformance `u64-arith`/`u64-overflow`). Units/uncertainty remain deferred as library-layer contract.
- [ ] Matrices, a documented decision on transcendental functions (exp/log/sin) and how to keep them reproducible.

**Exit criteria:** every operation has an exact contract and conformance fixtures; results are checked against
independent oracles (exact rational arithmetic, a separately written reference), not only against the interpreter.

### S2 — Statistical inference operations

- [x] Seeded two-sided permutation tests (correlation, mean difference) with the add-one p-value.
- [x] Multiple-comparison correction (Bonferroni, Benjamini-Hochberg).
- [x] Percentile bootstrap CI for the mean and Cohen's d (spec section 17), checked against `statistics` and a coverage simulation.
- [ ] Rank correlation, Fisher/chi-square tests, bootstrap for other statistics. Partial implementation merged in #167: `core.stats.fisher_exact` (exact two-sided probability<=observed with fail-closed underflow), `core.stats.chi_square` (portable Decimal upper-tail p-value for 2x2 df=1, no libm transcendental calls), and `core.stats.bootstrap_ci.median` (deterministic SplitMix64 percentile bootstrap with overflow-safe midpoint). Independent stdlib-only Fraction/Decimal/SplitMix64 oracle merged in #171 (44 tests). Conformance: 138/138 interpreter and 138/138 Python backend; the browser verifier replays deterministic `f64a.rank`, `f64a.corr.pearson`/`corr.spearman`, `f64a.var.sample`/`std.sample`/`append`, `stats.cohens_d`, `scan.corr.r`/`scan.spearman.r`, `fisher_exact`, `chi_square`, `p_adjust.bonferroni`/`bh`, `confirm.bh`, and `split.discovery`/`holdout`, while PRNG-dependent statistics and WASM remain unsupported. S2-3 remains partial until the remaining statistical scope is completed.
- [x] Browser verifier (`web/`) independently verifies the supported i32/i64/bool and scalar-f64 receipt subset, basic `f64[]` operations (`len`, `get`, `sum`, `mean`, `min`, `max`), bounded scalar `core.loop.fold`, and deterministic Track S statistics (`f64a.rank`, `f64a.corr.spearman`, `scan.corr.r`/`scan.spearman.r`, `fisher_exact`, `chi_square`, `p_adjust.bonferroni`/`bh`, `confirm.bh`, `split.discovery`/`holdout`); remaining array operations, PRNG-dependent statistics, and capability/effect graphs remain unsupported and must fail closed.
- [x] Worked experiment on real data: `examples/experiments/iris.nova` (pre-registered family of 4 tests, seeded permutation p-values, BH/Bonferroni, Cohen's d, bootstrap CIs) with a committed receipt that verifies on both backends; effect sizes and correlation match SciPy to ~1e-15 (`tests/test_iris_experiment.py`). It re-derives well-known facts about Iris; it is **not** a new scientific discovery.
- [x] Exploratory discovery run with discovery/holdout split, FDR control and replayable receipts on the 114 suras (`examples/experiments/quran-explore/`): 130 tests, 16 candidates, 4 confirmed on the holdout (3 known structural facts, 1 marginal lead). Honest reading in its README.
- [ ] Explorer's structural permutation test expressed as a NOVA graph and run as a conformance target:
      Explorer (JavaScript) and NOVA must produce the same numbers for the same data and seed.
- [ ] Power and minimum-detectable-effect estimation, so a "null result" can be reported honestly.

**Exit criteria:** NOVA reproduces published reference results and Explorer's own computations bit-for-bit or within a documented tolerance.

### S3 — Signal and text operations

- [ ] FFT and filters, n-gram and frequency statistics for text and audio.
- [ ] File and audio access as capability-gated effects (`File.Read`, `Audio.Read`), never ambient authority.

### S4 — The `experiment` construct (the heart of the language)

An experiment is a first-class value, not a script. Planned fields:

- a falsifiable **hypothesis** and an explicit **null model** (what would be true if there were no effect);
- a **preregistered** significance level, test, number of permutations, and seed, fixed before data is bound;
- **hashed data references**, so the exact data that produced a finding can be re-identified;
- a declared family of comparisons, with the correction applied by the language;
- a **Finding** with status `unreviewed | supported | refuted | inconclusive`, plus the evidence that justifies it.

Rules the language enforces (fail closed): no `supported` without a null model and a corrected p-value; no changing
alpha, test or data after seeing results (a change creates a *new* experiment, linked to the old one); no p-value
without the number of tests that were run.

- [x] Experiment/Finding schema and validator. `src/nova/experiment.py` and `nova-experiment` validate strict `nova.experiment/0.1` / `nova.finding/0.1` JSON: hypothesis, explicit null model, preregistered alpha/test/permutations/seed, hashed data references, declared comparison family, canonical experiment-digest binding, recomputed correction values, and fail-closed status/evidence rules. Tests: `tests/test_experiment.py`. This is schema/consistency validation, not an experiment engine or replay.
- [ ] Executable archives: Explorer's NOVA-OBS observations become runnable graphs, and graphs export NOVA-OBS. Partial explicit bridge: `src/nova/archive.py` binds validated `raw`/`measurements` paths to caller-supplied graph inputs and exports verified receipts as `analysis.receipt`; it does not infer graphs or make S4-2 complete.
- [x] Replay: anyone can re-run an experiment from its archive and obtain the identical Finding. Bounded implementation: `replay_archive_finding`/`replay_archive_execution` replay archive bytes containing the original archived source bytes (`docs/changes/S4-3.md`, `tests/test_archive_bridge.py`, 23 tests pass). Deterministic replay/receipt comparison evidence only; not proof of scientific truth or authorship.

**Exit criteria:** an independent party can re-run a published experiment from its archive alone and get the identical result; attempts to p-hack are rejected by the validator, with tests.

### S5 — Verification and proof

- [x] Contracts (`core.bool.assert`) that abort execution when violated.
- [x] Graph-level `require` / `ensure` contracts as **run-time checks** (spec section 16; NOVA Text `require NODE`, `ensure NODE`; both backends; covered by the module hash in receipts). Idea: Rattle `requires`/`ensures`, SPARK, Eiffel. They are not proofs.
- [x] Report which contracts a module declares (so a weak or missing contract is visible), and prove contracts statically for restricted cases. `python -m nova.contracts` reports `requires`/`ensures` and runs a sound but incomplete abstract interpreter for pure `bool`/`i32` graphs with direct input-vs-constant preconditions, interval-safe checked arithmetic, comparisons, and boolean connectives/select. Results are `proven`, `disproven`, `unproved`, or `vacuous`; everything outside the fragment stays `unproved`. Tests: `tests/test_contract_report.py`, `tests/test_contract_proof.py` (11 tests); not a general theorem prover or SMT integration.
- [x] Receipts record the trusted base (validator, numeric kernel, runtime) and mark effectful steps as trusted assumptions. Optional `nova.receipt/0.3` adds digest-covered `trustedBase`, exact per-step `assumptions` for `core.i32.trace` (`trace.write`; host grants authority and external effect output is outside the receipt), and optional contracts; `0.1`/`0.2` remain unchanged. Python and browser verifiers both enforce the schema and replay the supported trace subset under the declared assumptions. Tests: `tests/test_receipt.py` (`TrustedBaseReceiptTests`). This is explicit trust and reproducibility metadata, not proof of host honesty or effect correctness.
- [x] Property-based tests for every numeric operation (algebraic laws, monotonicity, invariances such as permutation invariance of sums). `tests/test_numeric_properties.py` covers all 44 operations registered in `nova.numeric.NUM_OPS` with seeded algebraic/statistical property laws and a coverage guard; finite sampled evidence, not formal proof.
- [ ] Differential testing against independent implementations (Explorer/JavaScript, exact rational arithmetic).
- [ ] Machine-checked semantics for the stable core (SMT/proof assistant) with a stated trusted computing base.
- [ ] Machine-checkable *proof objects* attached to findings (the exact evidence a verifier needs, not a claim of correctness).

### S6 — AI-assisted authoring

- [ ] A machine-readable catalog of experiment operations; language models propose experiments, the validator and
      experiment engine are the judges. Nothing a model proposes is accepted without validation and replay.
      Partial slice (`docs/changes/S6-1.md`, STATUS: partial): deterministic `nova.operation-catalog/0.1` catalog and proposal validation/derivation replay exist (`src/nova/catalog.py`, `tools/op_catalog.py`, `tests/test_operation_catalog.py`, 10 tests pass). Missing: raw-data p-value recomputation/execution, full model-proposal workflow, and any model call/trust.

### S7 — Backends and performance

Only after the S1–S5 semantics are frozen; performance claims require reproducible benchmarks (see Stage 3).

## Stage 4 — Verifiable discovery (new focus)

**Status: In progress (first slice).** `nova.receipt` binds module, inputs and result with SHA-256 digests over canonical JSON; `nova-receipt make|verify` re-executes on both the interpreter and the Python backend.

- [x] Receipt format `nova.receipt/0.1` and verifier; tamper and garbage-input tests.
- [ ] Explorer integration: submit a receipt, re-execute, show verified/failed (MDM1.org change; separate reviewed PR).
- [x] Explicit casts and i64 arithmetic (2026-12-23; Python executors share one implementation, browser has an independent BigInt implementation with differential tests).
- [x] Compile-time `repeat i in A..B { ... }` unrolling in NOVA Text (literal bounds, depth <= 4, <= 250,000 expanded lines). It is a macro, not a runtime loop: the IR and backends are unchanged. Bounded data-dependent loops (`core.loop.fold`) and `i64` are implemented in the Python executors; the browser independently verifies `i64` and bounded scalar loops up to 5,000,000 body-node evaluations. See examples/collatz_loop.nova and examples/collatz_claim.nova.
- [x] Worked example: `examples/euler_primes.nova` (a 30-line source using `repeat`) finds the known counterexample n=40 to Euler's `n*n+n+41` primality claim; its receipt verifies on both backends. This re-derives a known fact; it demonstrates the pipeline, not a new discovery.
- [x] More worked examples (identity checks over a finite range) once loops exist; unrolled graphs grow quickly. Added `examples/odd_square_identity.nova` and `examples/gauss_sum_identity.nova` (finite checks k=1..10000 via `core.loop.fold`, receipts replay, mutated relations refuted; `tests/test_finite_identity_examples.py`).
- [ ] Optional signatures for authorship (receipts alone do not prove who made them).

**Exit criteria:** a third party can verify an example finding from the receipt alone, on a runtime that shares no code with the one that produced it.


X-3 partial runtime note: `src/nova/tensor.py` validates tensor descriptors and extracts finite numeric data from validated OBS records; Core tensor ops and executable archive conversion remain unimplemented.


S2-5 partial runtime note: two-proportion seeded Monte Carlo power and positive-increase MDE operations are implemented in the Python interpreter/compiled backend and replayed by the browser verifier using a two-sided Fisher exact test; independent exact-Fisher oracle, bounded-work tests, and seeded Python-vs-browser edge-grid cases are included. Browser replay enforces the same default input/work limits with a 5,000,000-work-unit cap. WASM support and full cross-backend conformance remain open.

S1-4 partial runtime note: `core.f64m.transpose` and `core.f64m.matmul` v1 are implemented over explicit row-major `f64[]` in the interpreter, compiled Python backend, and browser verifier. Python and browser use exact binary64-unit accumulators with one final rounding; work and output cells are bounded. WASM now supports a bounded single-input/single-output transpose ABI using host-planned wasm32 memory (merged and CI/security verified in PR #480); WASM matmul and full cross-backend conformance remain outstanding. No first-class matrix type is introduced.


S2-2 compiled-Python cancellation parity note: `execute_module_compiled(..., cancelled=...)` now checks cooperative cancellation at graph-node, loop-iteration/body-node, and selected conditional-subgraph safe points. Matching structured error payloads are tested against the reference interpreter. Host code is not forcibly interrupted; Browser/WASM remain separate.
