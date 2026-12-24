# NOVA Core v1 — Semantic Design Blueprint

**Status:** Working design proposal; not a frozen specification.  
**Target:** Establish the semantic contract that every NOVA frontend, validator, interpreter, compiler, verifier, and AI agent must share.  
**Relationship to v0.1:** Additive design direction. This document does not silently change the existing Core Graph v0.1 or claim that proposed features are implemented.

## 1. Design objective

NOVA Core is the language-independent semantic contract of NOVA. It is not a syntax, a single compiler IR, a virtual machine instruction set, or a natural-language prompt format.

A conforming implementation must answer unambiguously: what values and types exist; which operation produces each value; what must happen before execution; which state or external resources can be observed or changed; which authority is required and who grants it; what happens on failure, cancellation, retry, and partial completion; which results are deterministic; which resource bounds are enforceable; and what evidence demonstrates conformance.

The Core must be stable enough for independently developed frontends and backends to agree, while remaining small enough to implement and test.

## 2. Non-goals and guardrails

Core v1 is not intended to replace every source language, expose every hardware feature directly, encode unrestricted natural language as executable instructions, promise speedups without benchmark evidence, or treat a hash, receipt, type check, or passing test as proof of program intent or correctness.

Python remains useful for the reference implementation and research harness. It is not the definition of NOVA semantics and must not become a permanent semantic dependency. Backend selection (LLVM, MLIR, Cranelift, WebAssembly, native code, or other targets) is deferred until Core contracts and representative workloads justify it.

## 3. Layer model

| Layer | Responsibility | Must not own |
|---|---|---|
| NOVA Text and language frontends | Human/AI authoring, parsing, diagnostics, source maps | Runtime meaning |
| Core semantic model | Types, values, operations, control flow, effects, errors, determinism | UI syntax or target-specific codegen |
| Validator and verifier | Static legality, type/effect/authority checks, resource declarations | Guessing unknown operation behavior |
| Runtime contract | Scheduling, cancellation, resource accounting, capability checks | Frontend-specific syntax |
| Operation packages | Versioned domain operations and conformance suites | Hidden ambient authority |
| Backends | Preserve Core semantics on a target or reject unsupported programs | Redefining operation meaning |

The reference interpreter is an executable specification aid, not the only allowed runtime. Its behavior must be checked against normative tests.

## 4. Semantic domains

### 4.1 Values and types

The type system should be layered rather than a flat list:

- Primitive: bool, signed/unsigned fixed-width integers, IEEE floating-point formats, and explicitly sized byte sequences.
- Structural: tuples, records, tagged unions, and fixed/dynamic sequences.
- Tensor: element type, rank, shape constraints, layout, and numeric semantics.
- Resource handles: opaque, non-forgeable references whose authority and lifetime are checked by the runtime.
- Function/region signatures: explicit parameter, result, effect, and capability contracts.

Rules:
- No implicit numeric narrowing, signedness changes, float/integer conversion, or bool/integer conversion.
- Every conversion is an explicit versioned operation with specified rounding, overflow, and failure behavior.
- Integer operations are explicitly checked, saturating, or wrapping; never implementation-defined.
- Floating-point behavior identifies format, rounding, exceptional-value policy, subnormal policy, and reproducibility tier.
- Shape compatibility is statically checked when possible; dynamic checks are explicit and produce typed errors.
- An opaque handle is not serializable as an ordinary data value and cannot be forged by supplying its textual identifier.

Important compatibility note: Existing v0.1 support is narrower than this target. i64, u32, u64, and f32 are not yet general input/operation types; bytes, tensor, and tuple remain proposals. The implementation support matrix is authoritative for current behavior.

### 4.2 Operations

An operation is identified by a globally stable name plus semantic version. Every operation definition must publish exact input/output schemas, constraints and shape rules, effects and capability requirements, preconditions, postconditions and typed errors, determinism and environment dependencies, resource complexity and enforceable limits, cancellation and partial-effect behavior, backend support, and normative conformance vectors.

Unknown operations or versions are rejected. Display labels, comments, and model-generated explanations never override the operation definition.

### 4.3 Graphs, regions, and control flow

The current v0.1 DAG is retained as a deliberately restricted subset. A narrow experimental v0.1 `core.region.if` extension now provides pure scalar then/else graphs with explicit arguments and one result; both branches are statically checked and only the selected one executes. Pure conditional regions may nest to 16 levels, with recursive graph-reference cycles rejected. It does not provide general region parameters/yields, nested loops, effects, or a portable Core v1 budget. Existing `core.bool.select` remains eager. Core v1 should evolve toward a complete region-based graph with explicit control flow:

- Basic blocks or structured regions.
- Conditional branches with typed merge values.
- Bounded and unbounded loops with explicit loop-carried values.
- Function/region calls with declared signatures.
- Explicit return, break, continue, and cancellation edges.
- Deterministic semantics for observable ordering.

No runtime loop may be simulated by silently unrolling source text. Compile-time repetition and runtime iteration are distinct constructs.

A future control-flow proposal must define dominance, reachability, region ownership, SSA/merge semantics, termination behavior, and validation complexity before implementation.

### 4.4 State, memory, and resources

Memory must not be an untyped escape hatch. The design must specify allocation ownership and lifetime; immutable values versus mutable regions; aliasing and borrow/exclusive access rules; bounds, alignment, and layout; atomicity and memory ordering where concurrency is supported; and deterministic cleanup and resource release on all exits.

Resource handles are linear or otherwise lifecycle-governed values. Copying, sharing, closing, and transferring them must have explicit semantics.

### 4.5 Effects and capabilities

Effects describe what an operation may do (for example: read a resource, write a resource, perform network I/O, access a clock, or emit an external event). Capabilities are unforgeable authority supplied by the host.

Required invariants:
- A declaration requests authority; it never grants authority.
- The host grants the narrowest scoped capability possible.
- The runtime checks authority at the operation boundary, not only during initial validation.
- Revocation, expiry, delegation, and scope are explicit.
- Pure operations cannot acquire ambient authority.
- Effect conflicts require explicit ordering or a declared concurrency/consistency contract.
- A backend must not widen an operation's effects.

### 4.6 Errors, cancellation, and transactions

Errors are structured values with stable error codes, operation identity, node/region location, and optional diagnostic details. Human-readable messages are not the compatibility contract.

The Core must distinguish validation errors, execution errors, resource-limit errors, capability/authorization errors, cancellation, and backend unsupported errors.

Cancellation is cooperative at defined safe points. Operations that perform external effects must state whether they are atomic, transactional, compensatable, or may leave partial effects. The runtime must never imply rollback when it cannot guarantee it.

### 4.7 Determinism and reproducibility

Every operation declares one of:
- Pure deterministic: same specified inputs produce the same specified output.
- Environment deterministic: deterministic only with a pinned environment/configuration.
- Seeded deterministic: randomness is fully determined by an explicit seed and specified algorithm.
- Nondeterministic: depends on external state, scheduling, time, devices, or other declared sources.

Receipts must record the semantic program identity and environment facts needed by the operation's declared reproducibility tier. A receipt is evidence of recorded execution, not proof that the result is true or that the host was honest.

### 4.9 Evidence and formal proof

NOVA must distinguish static validation, finite testing, runtime contract checks, receipt reproduction, independent replication, formal proof, and source-to-target refinement. These labels describe different evidence and MUST NOT be collapsed into one `verified` status.

- A runtime `ensure` is a check for the inputs of one execution, not a theorem over all inputs.
- A receipt demonstrates reproducibility under the stated module, inputs, semantics, and verifier; it does not prove program intent or a scientific hypothesis.
- A finite conformance suite is evidence about its covered corpus, not exhaustive correctness.
- A formal proof claim must bind an exact typed proposition, canonical Core digest, Core and operation semantic versions, assumptions, proof format, checker identity, and trusted-base declaration.
- Proof-producing solvers and AI agents are untrusted. A separate, small checker must accept the proof object before a claim can be labeled formally proved.
- A backend refinement claim must identify every source-to-target transformation and target model. A missing link breaks the end-to-end claim.

The proposed artifact and claim model is specified separately in [Proof artifacts and verification claims](PROOF-ARTIFACTS-001.md). It is not implemented. Existing receipt formats and their reproducibility semantics remain unchanged.

### 4.8 Resource accounting and isolation

Resource policy has distinct layers and must not conflate them:
- Static validation limits (graph size, nesting, declared tensor dimensions).
- Deterministic logical work budgets (steps, elements, iterations).
- Runtime quotas (memory, file descriptors, handles, concurrency).
- Wall-clock deadlines and cancellation.
- Operating-system or hardware isolation.

A logical budget is not a sandbox. A production runtime must enforce host-level limits independently of Core declarations. Every backend must publish which limits it actually enforces; unsupported limits must fail closed or be explicitly marked unavailable.

## 5. Canonical execution contract

A conforming execution pipeline follows this order:

1. Parse a supported frontend format into a versioned Core module.
2. Resolve every operation by exact identifier and semantic version.
3. Validate structure, types, regions, effects, capabilities, and resource declarations.
4. Negotiate backend support without changing semantics.
5. Bind inputs and host-granted capabilities.
6. Execute with explicit scheduling, budgets, cancellation, and error propagation.
7. Validate postconditions before publishing outputs.
8. Produce an execution record/receipt whose claims are limited to facts actually observed.

A backend that cannot preserve a required semantic property must reject the program or use a conforming fallback. Silent approximation is forbidden unless the operation explicitly permits it and records the approximation contract.

## 6. Conformance architecture

Conformance is layered:
- Schema conformance: canonical module structure and version handling.
- Validator conformance: accepted/rejected programs and exact error classes.
- Operation conformance: shared input/output/error vectors for every operation version.
- Runtime conformance: ordering, cancellation, resource accounting, capability revocation, and cleanup.
- Backend conformance: semantic agreement with the reference behavior.
- Cross-implementation conformance: independent implementations consuming the same fixtures.

The test corpus must include positive, negative, boundary, adversarial, and differential cases. Golden outputs alone are insufficient for nondeterministic operations; those require property-based or distribution-aware tests with explicit tolerances.

## 7. Versioning and compatibility

Use separate version axes: module format version; Core semantic version; operation semantic version; frontend syntax version; and backend capability profile.

A syntax change must not silently change Core meaning. An operation bug fix that changes observable results requires a new semantic version or an explicitly justified compatibility rule. Backends publish a machine-readable support profile.

No v1 freeze until the compatibility policy, canonical identity/hash scope, error taxonomy, and migration path from v0.1 are reviewed.

## 8. Proposed implementation sequence

1. Close the v0.1 audit: verify every public claim against code/tests; publish an implemented/proposed/deferred manifest; review all fixtures and test categories.
2. Semantic invariants: write normative definitions for values, operation identity, errors, effects, determinism, and budgets.
3. Control-flow RFC: specify structured regions, branch selection, bounded-loop state and limit semantics, and typed yields independently of a backend. Function calls, recursion, and their ABI remain a follow-up design so this first RFC does not silently settle those separate decisions.
4. Memory/resource RFC: define ownership, aliasing, lifetime, and resource cleanup.
5. Capability RFC: define host grants, scope, expiry, revocation, and delegation.
6. Executable spec: add a small reference implementation plus language-neutral conformance fixtures for each accepted semantic feature.
7. Independent prototype: implement a second verifier/runtime in a different implementation language to test whether the contract is genuinely language-neutral.
8. Backend experiments: benchmark representative workloads and compare candidate lowerings only after semantic coverage exists.
9. Freeze candidate: publish compatibility guarantees, migration rules, support profiles, and a versioned conformance suite.

## 9. Decisions intentionally deferred

The following must not be selected by intuition or popularity alone: LLVM vs MLIR vs Cranelift vs direct WASM/native lowering; Python replacement or a mandatory implementation language; binary serialization and canonical wire encoding; a universal memory model before use cases and concurrency are specified; a single numeric reproducibility policy for all domains; package signing/governance and trust roots; and mandatory JIT, AOT, or interpreter execution.

Each decision requires a documented evaluation with representative workloads, portability, security, implementation cost, debuggability, and conformance results.

## 10. Exit criteria for the design phase

The Core v1 design phase is not complete until:
- Every semantic domain above has a reviewed normative proposal or an explicit deferral.
- v0.1 compatibility and migration are specified.
- At least three representative workloads are expressed and tested (numeric/data, stateful resource interaction, and control-flow-heavy).
- At least two independent implementations agree on the normative fixture corpus.
- Unsupported features and backend gaps are machine-readable.
- Security review confirms that declarations cannot manufacture authority and that resource limits are not misrepresented as isolation.

Until then, this document remains a blueprint, not a promise of implemented capability.
