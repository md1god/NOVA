# NOVA Universal Language & Machine Architecture Roadmap

**Status:** Strategic roadmap / research and engineering plan  
**Repository baseline:** experimental v0.1; existing implementation remains authoritative for what is currently implemented  
**Primary language:** NOVA  
**Architecture:** NOVA Core Graph and its versioned semantic contract  
**North-star:** an open, portable, machine-readable programming language and execution architecture that humans and independent AI agents can author, inspect, validate, execute, optimize, and independently verify across different hardware.

> This document is a plan, not a claim that the listed capabilities already exist. A milestone becomes Complete only when implementation, tests, evidence, documentation, and acceptance criteria are all present. The current code and FINDINGS.md remain the source of truth for implemented and verified capabilities.

## 1. Executive vision

NOVA is to become both:

1. **A general-purpose programming language** for applications, websites, services, games, scientific software, developer tools, embedded systems, and—after the necessary low-level capabilities exist—operating-system components.
2. **A universal machine-oriented semantic architecture**: a stable, typed, versioned representation between source languages, AI agents, compilers, runtimes, and hardware backends.

NOVA is not intended to replace binary machine instructions, processor architectures, or every existing language. Physical processors continue to execute their native instruction sets. NOVA's role is to provide a common semantic layer that can be lowered to those targets while preserving the program's specified meaning.

The ambition is not to force every developer or agent to use one syntax. It is to make different front ends and agents converge on one precise, interoperable semantic core.

### Mission statement

Make software easier to create and safer to evolve by making its meaning, data, dependencies, memory behavior, effects, permissions, assumptions, evidence, and execution targets explicit—and by making important claims independently checkable.

### Success is measured by working systems

NOVA succeeds only when independent developers can use it to build and ship useful software; independent implementations agree on semantics; libraries and tools exist; security boundaries are tested; performance is measured honestly; and agents from different providers can interoperate without trusting one another blindly.

## 2. Non-negotiable engineering principles

1. **Preserve working work.** No rewrite or removal without a demonstrated reason, migration plan, tests, and a replacement that passes the same conformance suite.
2. **One semantic truth.** NOVA Text, JSON, future front ends, agent-generated programs, and all backends must converge on the same versioned Core semantics.
3. **No silent semantic drift.** A backend must implement an operation exactly as specified or return an explicit Unsupported result.
4. **Evidence before claims.** A feature is not complete because a document, demo, generated file, or AI agent says it is complete.
5. **Execution is not proof.** A successful run, matching hash, passing test, runtime contract, formal proof, and true scientific hypothesis are distinct claims.
6. **Security is architectural.** A validator or Python interpreter is not a sandbox. Hostile programs must execute behind an enforceable isolation boundary.
7. **Safe by default, explicit escape hatches.** Checked arithmetic, explicit effects, least authority, bounded resources, and typed errors are defaults. Unsafe or nondeterministic behavior must be explicit and auditable.
8. **Reproducibility by design.** Pin versions, inputs, dependencies, compiler settings, seeds, and environmental assumptions where reproducibility is claimed.
9. **Performance by measurement.** Publish workload, hardware, toolchain, flags, warm-up, repetitions, variance, and baselines. Never claim universal superiority.
10. **Interoperability before isolation.** Prefer stable ABIs, schemas, and adapters over rewriting mature ecosystems without evidence.
11. **Small trusted core.** Keep proof checkers, canonical parsers, validators, and security-critical components small enough to audit.
12. **Human accountability.** AI agents can propose, implement, review, and test; protected operations, releases, trust changes, and security exceptions require explicit policy and accountable approval.
13. **No false discoveries.** Null, inconclusive, failed replication, and rejected hypotheses are first-class outcomes.
14. **Bilingual project documentation.** Any change to user-facing project behavior or the roadmap updates English and Arabic documentation together.
15. **Decision register.** Every substantial architectural choice records the problem, alternatives, evidence, risks, cost, compatibility impact, and acceptance tests.

## 3. Product identity and architecture

NOVA is one project with several coordinated products—not several competing languages.

### 3.1 NOVA Language

The human-readable programming language. It must support both approachable high-level programming and carefully controlled low-level programming. It will have a stable grammar, formatter, diagnostics, modules, package system, documentation, examples, and editor support.

### 3.2 NOVA Core

The canonical semantic representation: typed operations, values, dependencies, control flow, memory and ownership rules, effects, capabilities, contracts, resource bounds, source provenance, and versioned operation identities.

The graph is not merely a serialization format. It is the contract that every front end and backend must preserve.

### 3.3 NOVA Compiler

A compiler pipeline that parses source, resolves names and types, checks effects and contracts, lowers into Core, optimizes under explicit semantic rules, and generates target code. Compiler stages must be independently testable and inspectable.

### 3.4 NOVA Runtime

The execution environment for memory management, scheduling, errors, asynchronous work, I/O boundaries, resource accounting, capabilities, plugins, and diagnostics. A minimal reference runtime remains the semantic oracle; production runtimes must pass the same conformance suite.

### 3.5 NOVA Standard Library

A portable standard library for collections, strings, Unicode, math, time, files, networking, processes, concurrency, serialization, cryptography interfaces, testing, logging, and platform services. Platform-specific capabilities remain explicit.

### 3.6 NOVA SDK and Developer Environment

A complete toolchain: compiler, package manager, formatter, linter, language server, debugger, profiler, test runner, documentation generator, project templates, build system, dependency auditor, and IDE/editor integrations.

### 3.7 NOVA Agent Protocol

An open protocol for AI agents to exchange NOVA programs, Core graphs, operation schemas, plans, diagnostics, tests, execution receipts, proof artifacts, and review decisions. It must be provider-neutral and usable by Claude/Claude Code, Gemini, OpenAI/Codex, local models, and future systems through adapters.

### 3.8 NOVA Discovery and Verification

A scientific and engineering workflow for recording hypotheses, data provenance, preregistration, experiments, independent replication, counterexamples, null results, contracts, proof artifacts, and the exact limits of each conclusion.

## 4. Semantic architecture: the common contract

The architecture must define, version, and test these layers:

1. Source syntax and source maps.
2. Canonical serialization and stable identifiers.
3. Typed Core Graph and control-flow representation.
4. Type system and inference rules.
5. Memory, ownership, borrowing, lifetimes, regions, and resource rules.
6. Effects and capability-based authority.
7. Error, cancellation, panic, and recovery semantics.
8. Contracts and invariants.
9. Determinism, nondeterminism, and replay rules.
10. Scheduling and concurrency semantics.
11. Optimization legality and semantic preservation.
12. Backend ABI and target capability declarations.
13. Execution receipts and provenance.
14. Proof artifacts and independent proof checking.
15. Versioning, compatibility, migration, and deprecation.

### 4.1 Typed operation passports

Every Core operation must have a machine-readable passport containing:

- Stable operation ID and semantic version.
- Input and output types.
- Preconditions and postconditions.
- Effects and required capabilities.
- Memory and ownership behavior.
- Determinism classification.
- Failure modes and error types.
- Resource-cost model or declared unknown cost.
- Supported backend/target matrix.
- Conformance fixtures and independent reference vectors.
- Security notes and known limitations.

Generate the operation catalog, documentation, editor completion, validation schemas, and support matrix from this source of truth. Never maintain contradictory hand-written copies.

### 4.2 Semantic fingerprints

Define canonical encoding and domain-separated hashes for source, Core modules, operation passports, dependency locks, build inputs, execution inputs, outputs, and proof artifacts. Hashes identify content; they do not prove authorship, safety, or truth. Signatures and trust policies are separate.

### 4.3 Determinism classes

Classify operations as:
- Bitwise deterministic.
- Deterministic within a specified numeric tolerance.
- Seeded deterministic.
- Environment-dependent.
- Effectful or nondeterministic.

For nondeterministic operations, record the external inputs or event transcript required for replay where possible. Never label an execution reproducible if the necessary inputs were not captured.

### 4.4 Scheduling is separate from meaning

The semantic graph describes what a program means. A separate schedule describes where and when legal operations execute: CPU, threads, GPU, accelerator, browser, or remote worker. A scheduler may change the schedule only when the declared semantics permit it. Data races, ordering, floating-point differences, and side effects require explicit rules.

## 5. Language design goals

The language must be pleasant for humans and unambiguous for machines.

### 5.1 Core language features

- Variables, constants, expressions, functions, modules, imports, and packages.
- Structs, enums, tagged unions, tuples, generics, traits/interfaces, and pattern matching.
- Checked numeric types, explicit casts, fixed-width integers, floating-point types, strings, bytes, arrays, slices, maps, sets, and user-defined types.
- Control flow: if/else, match, loops, iteration, recursion with defined resource behavior, and async workflows.
- Typed errors and explicit result handling; no hidden exception behavior in the semantic core.
- Documentation comments, annotations, source maps, and structured diagnostics.
- Compile-time evaluation and macros only with bounded expansion, hygienic rules, and deterministic behavior.
- Foreign declarations and explicit ABI boundaries.
- Stable formatting and readable diagnostics.

### 5.2 High-level and low-level modes

High-level programming should make common work concise and safe. Systems programming should expose precise control over layout, allocation, alignment, atomics, interrupts, device access, and ABI details.

These are not separate languages with conflicting meanings. They are controlled capabilities and language features layered over one semantic model. Unsafe operations must be isolated in explicit blocks/modules with declared invariants and reviewable boundaries.

### 5.3 Multiple authoring surfaces

NOVA may support:
- Idiomatic NOVA source for humans.
- Canonical JSON or binary Core encoding for tools.
- A constrained structured authoring interface for AI agents.
- Optional domain-specific front ends for shaders, queries, experiments, UI, and workflows.

All surfaces must lower to the same Core semantics. Natural-language prompts are authoring input, never an executable semantic authority by themselves.

## 6. Memory, ownership, safety, and resource model

Research and specify before implementation. Compare Rust ownership/borrowing, region-based memory, reference counting, tracing garbage collection, arenas, and explicit allocation. Do not blindly copy one model.

Required capabilities:
- Safe default memory access and lifetime rules.
- Explicit ownership transfer and borrowing.
- Safe shared concurrency and atomic rules.
- Optional garbage-collected or reference-counted regions where appropriate.
- Deterministic destruction where required.
- Explicit allocation and allocator interfaces for low-level work.
- Bounds checks and defined overflow behavior.
- Stack, heap, thread, GPU, and device-memory resource models.
- CPU, memory, recursion, file, network, and GPU budgets.
- Cancellation and cleanup guarantees.
- A narrowly scoped unsafe escape hatch with explicit preconditions and audit trail.

A production sandbox must use OS or runtime isolation mechanisms, not merely language-level checks. Threat modeling, fuzzing, escape testing, and independent security review are required.

## 7. Compiler and backend strategy

Do not choose a compiler framework by fashion. Prototype and compare LLVM, MLIR, Cranelift, WebAssembly toolchains, and direct target approaches against NOVA's actual requirements.

Potential targets:
- Native CPU: x86-64 and AArch64 first, then other targets according to demand.
- WebAssembly: browser and server runtimes, with WASI where appropriate.
- GPU: Vulkan compute, CUDA, and other backends only after a portable compute contract exists.
- Embedded and microcontroller targets.
- Operating-system and freestanding targets.
- Remote and distributed execution targets.

Every backend publishes a support matrix, passes shared conformance tests, and rejects unsupported features. Native optimization must preserve semantics. Optimization validation may use differential testing, translation validation, proof checking for selected transformations, and debug provenance.

## 8. Standard library, packages, and ecosystem

A language is not useful at scale without libraries and maintainers.

### 8.1 Standard library domains

- Core collections, iterators, algorithms, strings, Unicode, regex, serialization.
- Numerics, linear algebra, statistics, random generation, units, and uncertainty.
- Filesystem, paths, processes, environment, time, clocks, and timers.
- Networking, HTTP, WebSocket, DNS, TLS integration, and protocol primitives.
- Concurrency, async, channels, synchronization, and structured task lifetimes.
- Data formats, databases, storage adapters, and query interfaces.
- Cryptography through audited implementations and safe APIs; do not invent cryptographic primitives.
- Logging, tracing, metrics, testing, property testing, fuzzing, and benchmarking.
- Platform APIs and GUI abstractions.

### 8.2 Package manager and registry

Design a secure package manager with:
- Semantic versioning and compatibility policy.
- Lockfiles and content-addressed packages.
- Reproducible builds and pinned toolchains.
- Dependency graph inspection and license metadata.
- Signature/provenance verification and publisher identity.
- Vulnerability advisories and yanked releases.
- Namespace protection, package ownership recovery, and malware reporting.
- Offline cache and private registries.
- Sandboxed build scripts and explicit build capabilities.
- Software bill of materials (SBOM).

A package hash is not a security review. Trust metadata, signatures, audits, and reproducible builds are separate signals.

## 9. Interoperability and migration

NOVA should cooperate with established ecosystems rather than demand an all-at-once rewrite.

- C ABI first as a stable interoperability foundation.
- Rust and C++ bindings with explicit ownership and exception/error translation.
- Python bindings for scientific, automation, and AI ecosystems.
- JavaScript/TypeScript and WebAssembly integration.
- C#, Java, Kotlin, Swift, and other bindings when demand and maintainers justify them.
- Import/export tools and gradual migration paths.
- Explicit contracts for foreign calls: types, memory ownership, effects, errors, resource limits, and trust level.

Calling foreign code does not make it verified. Its trust status must remain visible.

## 10. Developer environment and user-facing tools

Build a cohesive NOVA Studio/SDK:
- Cross-platform editor or IDE extension.
- Syntax highlighting, completion, hover documentation, refactoring, and diagnostics.
- Project explorer, templates, dependency manager, build/run/test controls.
- Interactive debugger with source-to-Core mapping.
- Graph/IR visualizer and dataflow inspection.
- Memory, CPU, GPU, and allocation profiler.
- Test explorer, conformance viewer, fuzz and property-test runner.
- Receipt and proof-artifact inspector.
- Documentation browser and API reference.
- Build, package, sign, and deployment workflows.
- Accessibility, localization, keyboard navigation, and usable command-line alternatives.

The IDE is a product built on stable language-server and tool APIs, not a prerequisite for the compiler.

## 11. Application domains and product tracks

These are destination tracks. They begin only when their required language, runtime, libraries, and backend gates are satisfied.

### 11.1 Websites and web services

- Server applications, APIs, streaming, WebSocket, authentication integration, database drivers, templates, and deployment adapters.
- Browser applications through WebAssembly and/or a JavaScript interop layer.
- DOM, browser APIs, UI components, routing, state, and accessibility.
- Full-stack project templates and end-to-end testing.

### 11.2 Desktop and mobile applications

- Native desktop UI abstractions and platform bindings.
- Windows, Linux, and macOS targets.
- Android and iOS targets when toolchain and platform constraints are met.
- Application packaging, signing, updates, permissions, and accessibility.
- Interoperability with native UI toolkits before attempting a fully custom toolkit.

### 11.3 Games and interactive media

- 2D/3D rendering, scene graph, asset pipeline, animation, audio, input, physics, collision, navigation, and networking.
- ECS/data-oriented architecture and deterministic simulation options.
- CPU multithreading and GPU compute/rendering.
- Editor, profiler, replay, and test harness.
- Integration with established graphics APIs and engines before building every subsystem from scratch.
- A demonstrator racing game is a useful end-to-end milestone only after the required runtime and graphics bindings exist.

### 11.4 Professional and scientific software

- CAD, simulation, engineering, visualization, data processing, financial and business applications.
- Numerical stability, units of measure, uncertainty propagation, audit logs, and domain-specific libraries.
- Reproducible computational notebooks and experiment packages.

### 11.5 Embedded systems and operating systems

- Freestanding compilation, startup code, linker scripts, memory maps, interrupts, atomics, device drivers, and hardware description interfaces.
- Cross-compilation, emulator and hardware test labs.
- Kernel prototypes and small embedded systems before a general-purpose OS.
- Bootloader, scheduler, virtual memory, filesystems, drivers, networking, security model, and userland only after each prerequisite is proven.

A complete operating system is a long-term research outcome, not an early milestone or a current capability.

## 12. AI-agent interoperability: the Universal Agent Protocol

The protocol must be open, provider-neutral, versioned, and independent of any one model vendor.

### 12.1 Shared artifacts

Agents exchange:
- Task intent and constraints.
- NOVA source and canonical Core Graph.
- Operation passports and schema versions.
- Dependency locks and build manifests.
- Plans, patches, and code-review requests.
- Test results, diagnostics, benchmarks, and coverage.
- Execution receipts, proof artifacts, provenance, and confidence/limitation labels.
- Rejected proposals and known counterexamples.

### 12.2 Agent roles

Define optional roles with clear permissions:
- Architect: proposes designs and decision records.
- Implementer: changes code within assigned scope.
- Compiler specialist: investigates parsing, lowering, and optimization.
- Verification agent: independently checks claims and artifacts.
- Security agent: threat-models and attacks the implementation.
- Performance agent: benchmarks and profiles.
- Documentation agent: synchronizes English and Arabic docs.
- Release authority: checks gates and prepares releases.

A role is a policy and workflow, not a claim that a model is inherently reliable.

### 12.3 Protocol requirements

- Version negotiation and capability discovery.
- Canonical schemas and stable identifiers.
- Structured errors and explicit unsupported features.
- Least-privilege, scoped, expiring credentials.
- Sandboxed tool execution and auditable action logs.
- Idempotent operations where possible.
- Provenance for agent, model/provider, toolchain, inputs, and changes.
- Human approval for protected actions.
- No secret sharing in prompts or source artifacts.
- Agent-generated code is untrusted until it passes the same gates as human code.

### 12.4 Multi-agent review

For high-risk changes, use independent model families or independent implementations where available. Assign adversarial review rather than asking every agent to agree. Record disagreements and evidence. Consensus is not proof; a small checker, executable test, or independent reproduction is stronger evidence.

Integrate Claude Code, Gemini, OpenAI/Codex, local models, and future agents through adapters. Do not make the Core Graph depend on a proprietary prompt format, tool protocol, or model API.

## 13. Discovery, exploration, and real verification

NOVA's Discovery track must distinguish four different activities:

1. **Exploration:** search data, inspect possibilities, generate candidate relationships, and propose hypotheses.
2. **Confirmation:** use preregistered tests, held-out data, suitable controls, and correction for multiple comparisons.
3. **Replication:** independent data, code, implementation, or team attempts to reproduce the result.
4. **Proof:** a formal or exhaustive argument accepted by a defined checker under explicit assumptions.

### 13.1 Discovery Engine

Planned components:
- Hypothesis and null-model schema.
- Data provenance, source hashes, licensing, and transformation lineage.
- Preregistration and immutable experiment versions.
- Discovery/holdout partitions and leakage checks.
- Multiple-comparison correction and power analysis.
- Counterexample search and property-based exploration.
- Parameter and model search with declared budgets.
- Negative, null, inconclusive, and rejected outcomes.
- Independent replay and replication packages.
- A claim ledger linking every conclusion to data, code, assumptions, and evidence.

### 13.2 Proof and evidence taxonomy

Never collapse these statuses:
- Parsed.
- Validated.
- Executed.
- Reproducible.
- Runtime-contract-checked.
- Independently replicated.
- Proof-checked.
- Empirically supported under stated design.
- Refuted or inconclusive.

A proof of program behavior does not prove that the program models reality correctly. A reproducible scientific calculation does not prove the hypothesis. A formal proof is conditional on its axioms, model, and trusted checker.

### 13.3 Proof artifacts

Separate execution receipts from proof artifacts. A receipt records what ran and whether it can be replayed. A proof artifact carries a formal claim and proof object tied to exact module and input identities. A small independent checker validates proof objects. The trusted computing base and assumptions must be listed.

## 14. Security and trust architecture

- Threat model per component and release.
- Capability-based access to files, network, processes, devices, secrets, and GPU resources.
- OS-backed sandboxing and privilege separation.
- Memory safety and unsafe-boundary review.
- Dependency and supply-chain scanning.
- Fuzzing of parsers, serializers, validators, runtimes, package manager, and protocol adapters.
- Differential tests between independent implementations.
- Reproducible builds and signed releases.
- Vulnerability disclosure and security response policy.
- Audit logs that do not leak secrets.
- Resource exhaustion, denial-of-service, path traversal, injection, confused-deputy, and sandbox escape tests.

No claim of full security or bug freedom. State the tested threat model and known gaps.

## 15. Optimization and self-improvement

NOVA may optimize itself, but it must not silently rewrite its own rules.

- Optimization passes declare preconditions and semantic preservation obligations.
- Keep source, Core, optimized Core, and generated-code mappings.
- Differentially test optimized and unoptimized outputs.
- Use translation validation or proof checking for selected high-risk transformations.
- Benchmark real workloads and reject regressions outside agreed budgets.
- Allow optimization proposals from agents, but require reproducible tests and review.
- Keep a rollback path and immutable release artifacts.
- Compiler self-hosting does not imply compiler correctness; bootstrap stages require independent reproducibility and diverse implementation checks.

A future self-improvement loop is: observe → hypothesize → design → implement in an isolated branch → test → fuzz → verify → benchmark → independent review → approve → release. No autonomous production deployment or trust-policy change by default.

## 16. Hardware and machine-level research

Research hardware only after workload evidence exists:
- Profile real NOVA workloads and bottlenecks.
- Define a portable execution model before any custom instruction set.
- Explore SIMD, vector operations, tensor/dataflow units, accelerators, and memory hierarchy.
- Simulate area, power, latency, throughput, and bandwidth.
- Compare against optimized CPU/GPU software.
- Prototype FPGA or specialized hardware only if results justify it.
- Preserve software fallback and portability.

A custom NOVA processor is optional research, not a prerequisite for NOVA to be a successful language.

## 17. Research synthesis and decision process

Study proven ideas without copying entire languages or importing their complexity.

Research matrix must cover Rust, C, C++, Python, Zig, Go, Haskell, Swift, Kotlin, C#, JavaScript/TypeScript, WebAssembly, LLVM, MLIR, Cranelift, Rattle, Dafny, Why3, Lean, Futhark, Halide, CUDA, SYCL, capability systems, and relevant operating-system/runtime designs.

For each, record:
- Problem it solves.
- Strengths and weaknesses.
- Semantics and implementation approach.
- What NOVA may adopt.
- What NOVA should avoid and why.
- Compatibility, complexity, security, and performance costs.
- A small prototype or evidence where practical.

Rattle is an influence for contracts and explicit proof obligations, not a replacement for NOVA. Python is useful for the reference implementation and scientific ecosystem, not a permanent restriction on NOVA's implementation language. Rust/C/C++ may implement compiler/runtime components and foreign libraries; that does not mean those languages are themselves written in NOVA.

Every adopted idea enters the Decision Register. Rejected ideas remain documented so the project does not repeatedly rediscover the same trade-offs.

## 18. Staged implementation roadmap

The stages below are ordered by dependency. Parallel research is allowed, but a later product track cannot be declared complete before its prerequisites pass.

### Stage 0 — Baseline audit and project charter
**Status: IN PROGRESS.** The current recursive Git tree at `main` commit `74903f2817e3229613ae5989b8e9249aefd6e400` contains 348 tracked file blobs (370 entries, including 22 directories): 15 source paths, 57 test paths, 34 documentation paths, and 7 workflow files. All 15 tracked modules under `src/nova/` have now been retrieved and reviewed at module level; this is not a line-by-line audit or exhaustive symbol/call-path review. The latest complete code CI and Pages deployment run is [51741388482](https://github.com/md1god/NOVA/actions/runs/51741388482), on tested code commit `733d940fd7a5a10b87a61af9c09e6328c57ef67d`: Python 3.10, 3.12, and 3.13 each passed 483 unit tests; interpreter and Python backend conformance each passed 129/129; WASM passed all 93 supported cases, with 36 explicitly skipped as unsupported and zero failures; both independent `f64` oracle jobs (Ubuntu x64 and ARM64) passed; and GitHub Pages deployment succeeded. The paired repository-maintenance run [51741388905](https://github.com/md1god/NOVA/actions/runs/51741388905) also passed. The security/quality audit [run 51742046437](https://github.com/md1god/NOVA/actions/runs/51742046437) passed on the documentation PR that refreshed the Stage 0 inventory. The latest `main` changes after the tested code commit are documentation-only merges (#121 and #122); the test result is not being presented as a fresh code test of those later documentation commits. Stage 0 remains open because tests, documentation claims, workflows, dependencies, and project policies have not all been content-audited and reconciled. The current scope ledger is [Stage 0 content audit](STAGE-0-CONTENT-AUDIT.md) ([Arabic](STAGE-0-CONTENT-AUDIT.ar.md)); the [Decision Register](DECISION_REGISTER.md) and [Language/Compiler Research Matrix](LANGUAGE-RESEARCH-MATRIX.md) remain research artifacts.

- [x] Preserve historical inventory snapshots at `96500e9` (269 tracked paths), `5143c9b` (321 blobs), and `90fddd7` (330 blobs); refresh the current inventory at `74903f2817e3229613ae5989b8e9249aefd6e400` to 348 blobs / 370 tree entries, including 15 source, 57 test, 34 documentation, and 7 workflow paths. The reproducible current scope is recorded in [Stage 0 content audit](STAGE-0-CONTENT-AUDIT.md).
- [x] Inspect the current overview, Core specification, architecture, support matrix, findings, threat model, key runtime/backend/receipt/verifier modules, selected tests, and CI workflow.
- [x] Record the inspected baseline and known scope limits in [AUDIT-BASELINE.md](AUDIT-BASELINE.md).
- [x] Create the initial [Decision Register](DECISION_REGISTER.md), distinguishing accepted decisions from provisional hypotheses and deferred choices.
- [x] Create the comparative [Language and Compiler Research Matrix](LANGUAGE-RESEARCH-MATRIX.md).
- [x] Correct the stale threat-model description of interpreter-only step/work budgets.
- [x] Add seeded random and curated edge-value browser receipt differential coverage for scalar `f64.sqrt`.
- [x] Align design-influence notes with implemented runtime contracts and the current `trace.write` capability effect.
- [x] Replace quadratic effect-ancestor storage with latest-ancestor propagation and add a 25,000-node ordered-chain regression test (CI passed on `b5eb99b`).
- [x] Reject correlation scans with fewer than three rows before allocating column lists; add an empty-input / maximum-column regression test (CI verified in run 51290353358).
- [x] Restrict experimental loop bodies to scalar values so array/statistical work cannot bypass the reference interpreter's estimated work budget (CI verified in run 51290353358).
- [x] Bound total NOVA Text `repeat` expansion work, including iterations, block visits, and boundary scanning (CI verified in run 51290353358).
- [x] Reject non-string graph names through the normal `NovaError` validation path rather than an unhandled Python exception (CI verified in run 51290353358).
- [x] Check `max_graphs` before constructing the graph-name index, with a hostile-input regression proving over-limit graph names are not inspected (CI verified in run 51290353358).
- [x] Extend the browser verifier for `i64` and bounded scalar loops with independent conformance tests (CI verified in run 51290353358).
- [x] Correct double-escaped newline fixtures in repeat and browser i64 tests; scan Python test files for similar cases (CI verified in run 51290353358).
- [x] Add `tests/test_sqrt_oracle.py`: an 800-digit `Decimal` oracle covering 12 distinct curated binary64 boundaries (including signed zero and subnormal edges) plus 128 seeded positive finite samples; generate 140 bit-pattern vectors and check JavaScript `Math.sqrt` against the same oracle.
- [x] Add `tests/test_f64_oracle.py`: an exact-rational (`fractions.Fraction`) oracle covering scalar add/sub/mul/div, all six comparisons, `neg`, and `abs` over 41 curated pairs plus 128 seeded pairs (169 unique input pairs; 244 unary inputs, including signed zero, subnormals, overflow, underflow signs, and zero divisors); generate 169 vector pairs and check 2,028 JavaScript results. Local Python and JavaScript checks passed; CI verification is recorded in FINDINGS.md.
- [x] Pass the square-root oracle on Ubuntu x64, Ubuntu ARM64, and macOS ARM64. Runs [51392086375](https://github.com/md1god/NOVA/actions/runs/51392086375) and [51407945252](https://github.com/md1god/NOVA/actions/runs/51407945252) passed all three architectures; per-commit runs after macOS job isolation (for example [51410075140](https://github.com/md1god/NOVA/actions/runs/51410075140)) gate Ubuntu x64/ARM64 and Pages deploy while macOS runs in the scheduled/manual workflow.
- [x] Convert the ad-hoc hostile-input checks into deterministic seeded mutation suites: `tests/test_fuzz_deterministic.py` (parser 350, JSON loader 250, validator 220, receipt verifier 180, observation archive reader 250) and 250 seeded browser-verifier receipt mutations in `tests/test_browser_verifier.py`, with minimized prior regressions retained in the focused test modules. Local tests passed without a new host exception or acceptance disagreement; CI verification is recorded in FINDINGS.md.
- [x] Add scheduled/manual superseded Dependabot action hygiene: `tools/prune_superseded_dependabot.py`, `.github/workflows/prune-superseded-dependabot.yml`, and 8 unit tests. Only `dependabot/github_actions/...` PRs from this repository are considered, and branches are deleted only when every bumped action version is already pinned equal or newer on the default branch. A live dry run identified four closed stale branches (PRs #64–#67); actual cleanup and CI verification are recorded in FINDINGS.md.
- [x] Add reproducible time and traced-memory benchmarks at the documented validation and execution limits: `benchmarks/limits_bench.py`, `benchmarks/LIMITS.md`, checked-in Windows/CPython results, and a smoke test in `tests/test_limits_bench.py`. The harness covers NOVA Text parsing, validation, per-graph and total over-limit rejection, interpretation under matching budget, and `f64a.sum` over 1,000,000 elements; results and caveats are recorded in FINDINGS.md.

- [x] Retrieve and review all 15 tracked `src/nova/` modules at module level; record each module's implementation boundary and explicitly retain the line-by-line/symbol/call-path review as unfinished.
- [ ] Complete content-level review of all source details, specs, tests, workflows, examples, and documented claims (tree enumeration and module-level source review are complete; repository-wide content review is not).
- [ ] Reconcile README, legacy roadmap, specs, support matrix, threat model, and FINDINGS.md completely.
- [ ] Freeze current v0.1 behavior as a compatibility baseline with a recorded full CI run.
- [ ] Define release/version, contribution, RFC, and evidence policies.
- [ ] Automate generation of the existing machine-readable feature/status manifest from implementation and conformance evidence.

**Exit:** complete inventory; consistent documentation; decision and research records reviewed; all CI matrix jobs green on the recorded commit; compatibility corpus frozen; implemented and planned status unambiguous.

### Stage 1 — Semantic core and specification freeze
**Status: In progress; v0.1 subset exists.**

- [ ] Specify canonical serialization, IDs, source maps, graph validation, and version compatibility.
- [ ] Specify control flow, functions, modules, typed errors, memory semantics, and determinism.
- [ ] Specify operation passports and generated support matrix.
- [ ] Expand conformance corpus, property tests, differential tests, and malformed-input cases.
- [ ] Freeze a stable Core v1 contract only after two independent implementations agree.

**Exit:** independent implementers can build compatible validators from the spec and pass the same published conformance corpus.

### Stage 2 — General-purpose NOVA language
**Status: Planned beyond current Text subset.**

- [ ] Design grammar and language reference.
- [ ] Add functions, variables, scopes, modules, imports, data types, structs, enums, generics, traits, and pattern matching.
- [ ] Add runtime control flow and bounded loops.
- [ ] Add typed errors, explicit casts, and diagnostics.
- [ ] Add formatter, linter, documentation comments, and language server.
- [ ] Keep syntax lowering to the existing semantic Core; no second execution model.
- [ ] Add refinement value types: a named type with a decidable predicate (for example a month is a `u8` from 1 to 12) checked at validation and at ingress, with typed errors (idea from Blood; a check is evidence for a value, not a proof).

**Exit:** build useful command-line applications and multi-module programs with stable tests and diagnostics.

### Stage 3 — Memory, ownership, effects, and runtime safety
**Status: First capability/effect slice exists; full model planned.**

- [ ] Compare ownership/borrowing, regions, reference counting, and tracing GC.
- [ ] Specify lifetimes, allocation, layout, aliasing, atomics, and unsafe boundaries.
- [ ] Implement typed errors, cancellation, cleanup, and structured concurrency semantics.
- [ ] Generalize capabilities and effects with scope, attenuation, expiry, resource identity, and quotas.
- [ ] Add CPU, memory, recursion, file, network, and device budgets.
- [ ] Implement host-enforced sandboxing separately from language validation.
- [ ] Add service effects: graphs declare the services they need, tests and receipts supply deterministic providers, and a receipt records which provider ran (idea from Blood `needs`/`provide`).

**Exit:** memory and effect semantics are specified and enforced; adversarial tests demonstrate the stated isolation boundary.

### Stage 4 — Native compiler and executable programs
**Status: Experimental C11 bootstrap native AOT path exists for a restricted `i32`/`bool` subset; the general native compiler and final backend architecture remain planned.**

- [x] Prototype a restricted native AOT build path through generated C11 and the host compiler (experimental subset only; see `docs/design/native-backend-bootstrap.md`).
- [x] Run the implemented scalar native subset through the shared conformance harness; report unsupported fixtures as skipped, not passed.
- [ ] Prototype LLVM, MLIR, and Cranelift paths against the same representative workloads.
- [ ] Select backend(s) by written decision record.
- [ ] Implement native code generation, linker integration, debug symbols, and source mapping.
- [ ] Build Windows and Linux command-line executables; add macOS/AArch64 when validated.
- [ ] Compare against equivalent C, C++, Rust, and Python programs.
- [ ] Publish reproducible performance and binary-size reports.

**Exit:** NOVA produces and runs native executables; all supported operations pass differential conformance; no unsupported operation is silently approximated.

### Stage 5 — Standard library and package ecosystem
**Status: Planned.**

- [ ] Implement collections, strings, Unicode, math, time, files, processes, serialization, and testing APIs.
- [ ] Add networking, async, concurrency, database interfaces, and platform APIs.
- [ ] Design package manager, registry, lockfiles, content-addressed storage, and offline cache.
- [ ] Add signatures, SBOM, license metadata, vulnerability advisories, and reproducible builds.
- [ ] Establish library review, maintenance, and deprecation policy.

**Exit:** third-party developers can publish, install, build, test, and reproduce multi-package NOVA projects.

### Stage 6 — FFI and migration ecosystem
**Status: Planned.**

- [ ] C ABI and C interoperability.
- [ ] Rust and C++ bindings with explicit ownership and error contracts.
- [ ] Python bindings and scientific-library interoperability.
- [ ] JavaScript/TypeScript and WebAssembly bindings.
- [ ] Binding generator and ABI compatibility tests.

**Exit:** NOVA applications can safely reuse established libraries without hiding foreign-code trust boundaries.

### Stage 7 — WebAssembly and web development
**Status: Experimental backend and CLI build path exist for a restricted scalar subset; full stage remains planned.**

- [ ] Expand WASM backend coverage and establish independent runtime conformance.
- [ ] WASI and browser capability profiles.
- [ ] DOM/browser API interop and JavaScript boundary.
- [ ] HTTP, WebSocket, server APIs, and database adapters.
- [ ] Front-end UI and full-stack templates.
- [ ] Deployable sample website and service.

**Exit:** a real interactive website and backend service are built, tested, deployed, and maintained primarily in NOVA.

### Stage 8 — Developer environment and NOVA Studio
**Status: Planned.**

- [ ] Language server, editor integration, formatter, debugger, profiler, and test explorer.
- [ ] Project wizard, package UI, build/run/debug workflows.
- [ ] Core Graph visualizer and source-to-machine inspection.
- [ ] Receipt/proof inspector and diagnostic explanations.
- [ ] Accessibility, localization, and cross-platform packaging.
- [ ] Add incremental verification: a content-addressed cache that skips unchanged graphs, tests and receipts, proven equal to a full run (idea from Blood incremental check/test).

**Exit:** an independent developer can create, debug, test, package, and publish a project without hand-building the toolchain.

### Stage 9 — Desktop and mobile applications
**Status: Planned.**

- [ ] Native UI and platform abstraction research.
- [ ] Windows/Linux/macOS application templates.
- [ ] Android/iOS integration after toolchain and ABI validation.
- [ ] Permissions, signing, packaging, updates, and accessibility.
- [ ] Ship one useful cross-platform reference application.

**Exit:** at least one maintained application ships on multiple target platforms with documented support.

### Stage 10 — Game development and graphics
**Status: Planned; racing sketch is not executable NOVA.**

- [ ] Graphics abstraction and rendering backend.
- [ ] GPU compute and shader interop.
- [ ] Input, windowing, audio, asset pipeline, animation, and scene management.
- [ ] Physics, collision, navigation, and deterministic simulation options.
- [ ] ECS/data-oriented libraries, multiplayer networking, and profiling.
- [ ] Build a small 2D game, then a 3D demonstrator, then a complete racing game.

**Exit:** a playable, packaged game is built primarily with NOVA; performance and compatibility are measured on named hardware.

### Stage 11 — Scientific computing and Discovery Engine
**Status: Existing numerical/discovery first slice; major expansion planned.**

- [ ] Units, uncertainty, matrices, linear algebra, signal processing, and reproducible numerics.
- [ ] Hypothesis, null model, preregistration, data lineage, and immutable experiment schema.
- [ ] Power analysis, leakage checks, replication workflows, and negative-result handling.
- [ ] Independent scientific oracles and cross-language comparison.
- [ ] Explorer archive reader with strict validation and round-trip conformance.
- [ ] Machine-readable evidence ledger and proof/receipt separation.
- [ ] Domain-specific packages for science and engineering.

**Exit:** an external researcher can replay an experiment, inspect provenance, reproduce results independently, and see exactly what was and was not established.

### Stage 12 — Security, formal verification, and proof system
**Status: Runtime contracts exist; static proof system planned.**

- [ ] Separate execution receipts from proof artifacts.
- [ ] Small independent proof checker.
- [ ] Exhaustive finite-range certificates and counterexample certificates.
- [ ] SMT integration for selected contracts, with solver/version provenance.
- [ ] Formal semantics for a stable Core subset.
- [ ] Fuzzing, sandbox escape tests, dependency security, and independent audit.
- [ ] Reproducible build and signed release pipeline.

**Exit:** claims labeled Proof-checked are accepted by the independent checker under documented assumptions; security claims match the tested threat model.

### Stage 13 — Concurrency, parallelism, and heterogeneous compute
**Status: Planned.**

- [ ] Structured concurrency, async, channels, synchronization, and atomics.
- [ ] Dependency-aware scheduler and effect-aware ordering.
- [ ] CPU parallel execution and race detection.
- [ ] GPU and accelerator scheduling.
- [ ] Distributed execution and remote workers where semantics permit.
- [ ] Determinism and numerical tolerance policy per operation.

**Exit:** parallel and heterogeneous backends pass conformance and race tests, with measured gains on disclosed workloads.

### Stage 14 — Universal Agent Protocol and AI-native development
**Status: Strategic design planned; existing AI authoring concepts are research only.**

- [ ] Define open schemas, version negotiation, operation discovery, and agent capability manifests.
- [ ] Define artifacts for tasks, source, Core, plans, patches, diagnostics, tests, receipts, and proofs.
- [ ] Build adapters for Claude Code, Gemini, OpenAI/Codex, and local models without vendor lock-in.
- [ ] Build agent roles, scoped permissions, branch isolation, and auditable handoffs.
- [ ] Create independent adversarial review and multi-model disagreement workflows.
- [ ] Build agent skills that produce code + tests + evidence, not code alone.
- [ ] Benchmark token cost, validity, repair rate, correctness, and task completion against source-code baselines.

**Exit:** agents from at least two independent model/provider families can exchange and review the same NOVA artifacts, run the same conformance suite, and independently verify accepted results.

### Stage 15 — Self-hosting and bootstrap
**Status: Planned.**

- [ ] Implement a compiler subset in a systems language.
- [ ] Implement the same subset in NOVA.
- [ ] Build NOVA compiler with the trusted bootstrap compiler.
- [ ] Rebuild the compiler with the newly built compiler.
- [ ] Compare outputs and test across independent environments.
- [ ] Document bootstrap trust, reproducibility, and remaining trusted components.

**Exit:** NOVA can compile its own compiler through a reproducible bootstrap chain. Self-hosting alone is not a proof of compiler correctness.

### Stage 16 — Embedded and operating-system development
**Status: Long-term planned research.**

- [ ] Freestanding target and cross-compiler.
- [ ] Startup, linker scripts, memory layout, interrupts, and device access.
- [ ] Embedded examples and emulator/hardware CI.
- [ ] Kernel prototype, scheduler, memory management, drivers, and filesystem.
- [ ] Userland, networking, security model, and system services.
- [ ] Independent architecture and security review.

**Exit:** first embedded targets and a narrowly scoped NOVA kernel prototype run on documented hardware/emulators. A complete general-purpose OS remains a separate long-term goal.

### Stage 17 — Hardware architecture research
**Status: Conditional; not a commitment to build a processor.**

- [ ] Analyze real workloads and stable hot operations.
- [ ] Propose optional instruction extensions or accelerators.
- [ ] Simulate area, power, latency, throughput, and memory.
- [ ] Compare with optimized existing hardware.
- [ ] Prototype FPGA/accelerator only when evidence justifies cost.
- [ ] Maintain portable software fallback.

**Exit:** a hardware proposal is accepted only if independently reviewed measurements justify it.

### Stage 18 — Open standard, governance, and ecosystem maturity
**Status: Long-term planned.**

- [ ] Publish stable language, Core, ABI, package, receipt, proof, and agent protocol specifications.
- [ ] Publish conformance suites and reference vectors under open terms.
- [ ] Support at least two independent compiler/runtime implementations.
- [ ] Define versioning, deprecation, compatibility, RFC, and security response processes.
- [ ] Establish independent implementation and interoperability events.
- [ ] Build a community-maintained library ecosystem and governance model.

**Exit:** NOVA is implementable from public specifications, interoperable across independent toolchains, and maintained without dependence on one model provider or one compiler implementation.

## 19. Cross-cutting quality gates

Every stage must use the gates relevant to its scope:

- Unit and integration tests.
- Data-driven conformance tests.
- Differential tests against an independent implementation.
- Property-based and metamorphic tests.
- Parser, serializer, validator, and runtime fuzzing.
- Adversarial security tests.
- Memory and resource exhaustion tests.
- Reproducible build and dependency checks.
- Cross-platform CI.
- Benchmark regression reports.
- Documentation and Arabic/English synchronization.
- Support matrix and FINDINGS.md updates.
- Independent review for high-risk semantic, security, and proof changes.

A green test suite means only that the tested cases passed. It is not universal correctness.

## 20. Release and compatibility policy

- Keep v0.1 behavior available as a recorded baseline.
- Introduce breaking semantic changes only through a versioned spec and migration plan.
- Use explicit operation and schema versions.
- Unknown operations, fields, or versions fail closed or return Unsupported; never guess.
- Keep canonical test vectors and old receipt verification where feasible.
- Publish compiler, runtime, standard-library, Core, and protocol compatibility matrices.
- Mark experimental, preview, stable, deprecated, and removed features distinctly.

## 21. Repository governance and maintenance workflow

For every change:
1. Read the relevant spec, implementation, tests, support matrix, and findings first.
2. Write a decision record for architectural changes.
3. Implement the smallest coherent slice.
4. Add valid, invalid, boundary, and adversarial tests.
5. Run the full relevant test and conformance suites.
6. Compare independent backends.
7. Update README English and Arabic sections, this roadmap status, docs, support matrix, and FINDINGS.md as appropriate.
8. Record exact commands, results, limitations, and commit/PR references.
9. Do not claim deployment, release, benchmark, or test success unless actually observed.

Do not let automated agent workflows trigger one another in an unbounded loop. CI and repair automation must have explicit permissions, concurrency limits, loop prevention, and auditable stop conditions.

## 22. First execution sequence after this roadmap

The next development work is deliberately conservative:

1. Audit and snapshot the current repository and tests.
2. Create the Decision Register and language research matrix.
3. Update the architecture/specification to describe the universal-language target without claiming future features exist.
4. Define the stable Core semantic contract and compatibility policy.
5. Expand NOVA Text from its current subset into a useful general-purpose language.
6. Design and test memory, ownership, effects, errors, and resource semantics.
7. Prototype native compiler backends and choose based on evidence.
8. Build the standard library, package manager, and SDK.
9. Add product tracks in dependency order: CLI/services, web, desktop/mobile, games, scientific tools, embedded/OS.
10. Add agent interoperability, independent verification, self-hosting, and hardware research when their prerequisites are met.

No phase is skipped because an AI agent can generate a convincing demo. The next phase starts when its exit criteria are met.

## 23. Decision register template

Every major proposal must record:

- ID and date.
- Problem and desired outcome.
- Alternatives considered.
- Relevant language/runtime research.
- Prototype and evidence.
- Semantic and compatibility impact.
- Security and trust implications.
- Performance and maintenance costs.
- Decision: accepted, rejected, deferred, or needs experiment.
- Acceptance tests and revisit conditions.

## 24. Honest current baseline

At the time this roadmap was written, NOVA is an experimental v0.1 project. Existing work includes a typed graph representation, validator, small NOVA Text subset, reference interpreter, experimental Python backend, first-slice capabilities/effects, runtime contracts, execution receipts, browser verification for a limited subset, conformance tests, and scientific/statistical discovery operations.

It does **not** yet have a production native compiler, complete general-purpose language, mature memory model, secure production sandbox, full standard library, package registry, full IDE, complete game/web/mobile stack, operating-system kernel, universal agent protocol, formal proof system, or custom processor.

The current implementation and [FINDINGS.md](../FINDINGS.md) determine what is actually built and verified. This roadmap describes the intended destination and sequence.

## 25. Reference project documents

- [README](../README.md)
- [FINDINGS ledger](../FINDINGS.md)
- [Current NOVA IR specification](../spec/NOVA-IR-v0.1.md)
- [Architecture](architecture.md)
- [Threat model](THREAT_MODEL.md)
- [Explorer integration](explorer-integration.md)
- [Support matrix](support-matrix.md)
- [Language design influences](design-influences.md)
- [Research and decision register](DECISION_REGISTER.md) (to be created)


## Stage 1 — Core v1 semantic design (started)

**Design artifact:** [Core v1 semantic blueprint](CORE-V1-SEMANTIC-DESIGN.md).

This stage defines the shared semantic contract before selecting a compiler framework or replacing the reference implementation language. It covers layered types, versioned operation contracts, explicit control flow, memory/resources, effects/capabilities, errors/cancellation, determinism, resource accounting, conformance, and compatibility.

**Current state:** initial blueprint committed. This is not a frozen specification and does not mean these features are implemented.

**Acceptance gates:** reviewed normative definitions or explicit deferrals for every semantic domain; v0.1 migration rules; numeric/data, stateful-resource, and control-flow workloads; agreement between two independent implementations; machine-readable backend support; and security review of authority and resource isolation.


## 26. Parallel execution operating model

Stages 0–18 describe maturity and dependency gates; they are not a mandatory serial queue. NOVA now uses parallel workstreams W0–W10 for baseline audit, Core semantics, language/front ends, compilers/backends, runtime/security, libraries/packages/interop, SDK/tooling, discovery/proof, agent interoperability, application/hardware destinations, and governance. Research and isolated prototypes can proceed concurrently; integration and production claims remain gated by semantic, conformance, security, and release evidence. The detailed workstream deliverables, status vocabulary, and merge rules are maintained in the [Parallel Execution Program](PARALLEL-EXECUTION-PLAN.md) and its [Arabic version](PARALLEL-EXECUTION-PLAN.ar.md).

**Status honesty:** opening these workstreams does not mean their technical deliverables are complete. Stage 0 remains incomplete, Core v1 remains unfrozen, and the existing v0.1 CI evidence remains the baseline until new work is independently verified.
