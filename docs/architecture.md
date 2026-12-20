# NOVA Architecture

**Document status:** proposal for v0.1  
**Project status:** design prototype

## 1. The problem

Conventional programs are expressed through language-specific constructs, lowered through compiler intermediate representations, and ultimately translated into target instructions. This ecosystem is powerful, but execution details are spread across many layers.

NOVA explores a different contract: represent a program as a versioned graph of typed operations. The graph describes:
- values consumed and produced by each operation;
- dependencies between operations;
- state and external resources that may be affected;
- capabilities authorizing those effects;
- defined failure behavior;
- required or permitted execution properties.

The representation is intended for AI generation, static validation, runtime scheduling, and lowering to multiple hardware targets. A graph is not inherently faster or simpler; those hypotheses must be tested.

## 2. Intent is not executable semantics

NOVA must not execute arbitrary natural-language intent. "Make the cars stay on the road" is ambiguous until mapped to a known operation with precise semantics and parameters.

The system separates authoring (a person or model proposes a program) from execution (a validator accepts only known operations and values). Natural-language descriptions may help authoring, but are not the trusted execution format.

## 3. Layered model

### 3.1 NOVA Text

A human-readable representation for authoring, review, diffs, and debugging. Text is parsed into the Core Graph. The graph and operation definitions, not source comments or display names, are the semantic authority.

### 3.2 NOVA Core Graph

A versioned, typed, directed graph. Nodes represent operations; edges represent values and dependencies. Nodes follow static-single-assignment principles where practical: each produced value has one defining node.

Every node has:
- a stable operation identifier and version;
- typed inputs and outputs;
- explicit dependency edges;
- declared effects;
- required capabilities;
- defined error behavior.

Control flow is explicit, not inferred from source order. The first draft restricts graphs to acyclic dataflow; structured loops and branches are later work.

### 3.3 Validator

Validation before execution includes format/version checks, operation resolution, type and shape checks, graph integrity, effect declarations, capability availability and scope, resource limits, and backend support.

Validation is not proof that a program achieves its intended goal. It establishes conformance to rules understood by the implementation.

### 3.4 Runtime and scheduler

The reference runtime defines observable behavior for supported operations. It manages value lifetimes, memory regions, capability handles, dispatch, dependency scheduling, cancellation, and failure propagation.

The scheduler may run independent pure operations concurrently. Operations with conflicting effects must be ordered according to the memory and effect model.

### 3.5 Backends

The first target is existing hardware. A backend lowers supported graph operations to a host compiler, runtime library, or device API. The reference interpreter remains the semantic baseline.

A NOVA-specific ISA or processor is not assumed. It should be considered only after the graph model, runtime, workloads, and bottlenecks are measured.

## 4. Core principles

### 4.1 Explicit types

Initial types should include fixed-width signed and unsigned integers, IEEE floating-point types with explicit precision, booleans, fixed and dynamic shaped tensors, records and tuples, bounded sequences, and opaque resource handles.

Implicit narrowing, reinterpretation, and unbounded shape assumptions are not allowed in the core semantics.

### 4.2 Explicit effects

Example effects:
- **Pure:** no observable state change.
- **Read(resource):** reads a named resource.
- **Write(resource):** mutates a named resource.
- **IO(channel):** communicates with an external channel.
- **Allocate(region) / Release(region):** manages memory or resources.
- **Device(device):** requires a device class.

Effect declarations are part of operation definitions and checked by the validator.

### 4.3 Capabilities authorize effects

A capability is an unforgeable runtime handle granting bounded authority, such as reading a dataset, writing a specific world state, or presenting a frame. A graph cannot gain authority merely by naming a resource.

Capabilities should be explicitly passed, narrowly scoped, revocable where practical, and checked by the runtime at the effect boundary. This is a security boundary, not a complete proof of correctness.

### 4.4 Parallelism is explicit but not mandatory

The graph exposes data dependencies. The runtime may schedule independent nodes concurrently. Programs must not depend on unspecified scheduling order. Shared mutable state requires explicit effects and ordering.

### 4.5 Semantic operations are bounded contracts

A high-level operation is useful only if it has a precise definition. An operation package must declare:
- identifier and semantic version;
- input and output types;
- effects and required capabilities;
- preconditions and postconditions where applicable;
- errors and resource bounds;
- deterministic or nondeterministic behavior;
- supported backend implementations;
- conformance tests.

An operation must not hide arbitrary unbounded behavior behind a friendly name.

## 5. Execution model

A conforming implementation should:
1. Parse source or load a serialized graph.
2. Resolve operation identifiers and versions.
3. Validate graph structure, types, effects, capabilities, and limits.
4. Build an executable plan.
5. Schedule nodes when dependencies are satisfied.
6. Check capabilities at effect boundaries.
7. Dispatch to the interpreter or a conforming backend.
8. Return typed results or a defined error.

Unknown operations, unknown semantic versions, missing capabilities, and invalid graphs must fail closed.

## 6. Determinism

NOVA distinguishes deterministic operations, environment-dependent operations, and nondeterministic operations. The runtime must not claim bit-for-bit reproducibility for floating-point or parallel operations unless the semantics and backend guarantees support it.

## 7. Portability and lowering

Portability means preserving defined behavior, not producing identical machine instructions. A backend must implement an operation according to its contract or report that it does not support it. Silent approximation is forbidden unless explicitly permitted with a defined tolerance.

## 8. What would make NOVA genuinely different?

The differentiator cannot be syntax alone. It must be demonstrated by a coherent combination of:
- a small, stable execution core;
- explicit types, dependencies, effects, and capabilities;
- semantic operations with testable contracts;
- a graph suitable for parallel scheduling;
- reliable lowering to multiple targets;
- measurable reductions in authoring tokens, translation overhead, defects, or runtime cost.

If these benefits do not appear in controlled comparisons, the design should change.

## 9. Research questions

1. Which operations belong in the small core, and which belong in versioned packages?
2. How should control flow and mutable state be represented without making the graph unwieldy?
3. What canonical binary encoding is compact, evolvable, and safe to parse?
4. Can the runtime preserve semantics across CPU and GPU backends?
5. Which capability model is expressive enough without becoming cumbersome?
6. Does direct AI generation of validated graphs outperform generation through existing languages?
7. Which measured bottlenecks, if any, justify a NOVA-specific instruction set?
