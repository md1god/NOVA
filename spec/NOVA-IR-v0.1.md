# NOVA Core Graph — Draft Specification v0.1

**Status:** Draft for discussion; not frozen.  
**Normative language:** MUST, MUST NOT, SHOULD, and MAY express intended requirements for a conforming v0.1 implementation.

## 1. Scope

This document defines the first proposed execution representation for NOVA. It does not define a physical processor ISA, a complete programming language, or a production binary format.

The initial model is a typed directed acyclic dataflow graph for straight-line programs. Explicit control-flow regions and loops are reserved for a later revision. This restriction keeps the first implementation small and semantics testable.

## 2. Program structure

A NOVA module contains a format version, module metadata, declared capabilities, operation declarations or references, and one or more named graphs.

Every graph MUST have unique node identifiers. Every output value MUST have exactly one producer, except for explicitly declared graph inputs and constants. A graph MUST NOT contain unresolved operation references.

## 3. Values and types

The initial core type set is:
- bool
- i32, i64
- u32, u64
- f32, f64
- bytes[N] for fixed-size byte sequences
- tensor<T, shape> for explicitly typed tensors
- tuple<T...>
- opaque resource handles declared by operation packages

The initial version SHOULD reject implicit numeric conversions. Conversions MUST be explicit operations. Integer overflow behavior MUST be specified by each arithmetic operation; the initial core should provide checked operations and separately named wrapping operations rather than leaving behavior undefined.

Tensor shape compatibility MUST be validated when statically knowable. Dynamic dimensions require explicit runtime checks.

## 4. Node model

Each node has:
- id: unique within its graph;
- op: stable operation identifier;
- version: semantic operation version;
- inputs: named references to values;
- outputs: named values and types;
- effects: declared effect set;
- requires: capability requirements;
- optional attributes with schema-defined types.

A node's meaning is defined by the referenced operation specification, not by its display name or comments.

## 5. Dependencies and ordering

A value edge creates a dependency: a consumer cannot execute until its producer has completed successfully.

Effectful operations additionally participate in ordering rules. Conflicting writes to the same resource MUST have an explicit ordering dependency or be rejected. Reads and writes MUST follow the resource's declared consistency model.

The initial implementation may conservatively serialize all effectful operations. Parallel scheduling is permitted only where independence can be established.

## 6. Effects and capabilities

An operation definition MUST declare its effects. A graph MUST declare the capabilities it expects to receive from its execution environment.

A capability is a runtime authority token, not a string name. A graph declaration requests access; it does not create or grant access.

The runtime MUST verify possession and scope of the required capability at the point an effect is performed. Missing, expired, revoked, or insufficient capabilities MUST fail closed.

## 7. Operation definition contract

Every operation in the registry MUST define:
1. Stable identifier and semantic version.
2. Input names, types, and constraints.
3. Output names and types.
4. Effects and required capabilities.
5. Preconditions and postconditions where meaningful.
6. Defined errors and failure behavior.
7. Resource limits or complexity constraints where relevant.
8. Determinism classification.
9. Backend support and conformance tests.

Implementations MUST NOT substitute an unknown operation with guessed behavior.

## 8. Initial core operations (proposed)

The first interpreter should implement only a small set:
- core.const
- core.input
- core.i32.add.checked
- core.i32.sub.checked
- core.i32.mul.checked
- core.i32.div.checked
- core.i32.rem.checked
- core.i32.add.wrapping
- core.i32.sub.wrapping
- core.i32.mul.wrapping
- core.i32.eq
- core.i32.ne
- core.i32.lt
- core.i32.le
- core.i32.gt
- core.i32.ge
- core.bool.and
- core.bool.or
- core.bool.not
- core.bool.select

Wrapping semantics (v0.1 draft): `core.i32.{add,sub,mul}.wrapping` compute the exact integer result and reduce it modulo 2^32 into the signed i32 range (two's complement), so `INT_MAX + 1 == INT_MIN`. They never fail. They are separate operations from the `.checked` family; an implementation MUST NOT substitute one for the other. Comparisons (`eq, ne, lt, le, gt, ge`) take two i32 and return bool. `core.bool.and/or/not` operate on bool only; there are no implicit conversions between i32 and bool, and operands are always evaluated (no short-circuit or side effects).

Input semantics (v0.1 draft): `core.input` has no inputs or attributes, one output `value` of type `i32` or `bool`, and its node id is the input's name. The caller supplies every input of the selected graph at execution time. A missing input, an input that is not declared by the graph, or a value of the wrong type (including a bool for an i32, or an i32 outside range) is an execution error; no coercion is performed. Inputs carry data only and grant no authority.

Division semantics (v0.1 draft): `core.i32.div.checked` truncates toward zero; `core.i32.rem.checked` takes the sign of the dividend, so `left == div * right + rem` whenever both are defined. A zero divisor is an execution error for both. `INT_MIN / -1` does not fit in i32 and is a checked-overflow error; `INT_MIN rem -1` is 0.

Potential later operations include explicit integer casts, bounded memory allocation and access, tuple construction and projection, tensor operations, structured loops and branches, and asynchronous I/O.

The exact identifiers and error model must be frozen before a stable v0.1 release.

## 9. Validation

A validator MUST reject:
- unknown format versions;
- unknown operation identifiers or versions;
- duplicate node IDs;
- missing input values;
- incompatible input types;
- invalid output declarations;
- dependency cycles in v0.1 graphs;
- undeclared or unsupported effects;
- missing required capabilities;
- invalid or excessive resource declarations.

Validation success means the graph conforms to checks implemented by the validator. It does not prove that the program fulfills a user's high-level objective.

## 10. Execution and failure

Execution begins only after validation succeeds.

If a node fails:
- its outputs are unavailable;
- dependent nodes MUST NOT execute using missing outputs;
- the runtime returns a typed error containing the node identifier and operation identifier;
- already-performed external effects cannot be assumed to roll back unless the operation contract explicitly provides transactional behavior.

Cancellation and resource cleanup behavior must be specified by the runtime.

## 11. Serialization

A canonical binary format is intentionally not defined in this draft. The first implementation should use a documented text/JSON interchange representation to stabilize semantics before optimizing encoding.

A future binary format must define versioning, canonical ordering, integer and length encodings, bounds on nesting and allocation, rejection of malformed and oversized inputs, and stable hash/signature scope if integrity or provenance features are added.

Compression or compact encoding must not change program semantics.

## 12. Conformance

A conforming implementation must publish supported format versions, supported operation identifiers and versions, validator test results, interpreter/backend conformance results, and known limitations.

The reference interpreter is the semantic oracle for operations it implements. A backend that cannot preserve an operation's specified behavior must reject it or use a conforming fallback.

## 13. Open issues

- Structured control-flow representation.
- Full memory model and aliasing rules.
- Floating-point edge cases and reproducibility.
- Capability lifecycle and delegation.
- Canonical serialization.
- Operation package governance and trust.
- ABI and foreign-function boundary.
- Debug metadata and source mapping.
