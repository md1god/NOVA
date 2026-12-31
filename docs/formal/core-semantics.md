# NOVA Core formal semantics (stable subset v0)

**Status:** normative specification for the selected stable subset only.  
**Format:** `nova.core-semantics/0.1` (document id).  
**Scope:** operational semantics for a deterministic, side-effect-free Core subset
already implemented by `nova.core`/reference runtime and covered by conformance.

This document is intentionally small. It does **not** claim a mechanized proof,
does not cover every Core op, and does not define WASM/native UB.

## 1. Abstract syntax (subset)

A module is a JSON object:

```text
Module ::= { "format": "nova.graph/0.1", "module"?: string, "graphs": [Graph, ...] }
Graph  ::= { "name": Ident, "nodes": [Node, ...], "outputs"?: { OutName: Ref, ... },
             "capabilities"?: {Cap: Authority}, "requires"?: [NodeId], "ensures"?: [NodeId] }
Node   ::= { "id": Ident, "op": Op, "version": 1, "inputs"?: {Port: Ref}, "outputs"?: {Port: Type},
             "attributes"?: Object, "capability"?: Cap }
Ref    ::= NodeId "." Port
```

Closed shape: unknown module/graph/node fields are invalid. Duplicate graph names,
duplicate node ids, and unknown references are invalid.

## 2. Types and values

Subset types:

```text
Type ::= "i32" | "bool"
Value(i32)  ::= integer v with -2^31 <= v <= 2^31-1
Value(bool) ::= true | false
```

`core.const` attributes carry exactly `{"value": ...}` and the value must be in
the declared output type domain. `core.input` declares output type and takes no
inputs/attributes.

## 3. Evaluation model

Evaluation is over a validated graph.

- **Data dependency:** node `n` depends on node `p` when any input ref of `n`
  resolves to `p.port`.
- **Well-formedness:** dependencies must be acyclic; every input ref must resolve
  to a declared output of an existing node.
- **Order:** execution order is a deterministic topological order of the DAG.
  Independent nodes are ordered deterministically (smallest node id among ready
  nodes; precondition/`requires` closures may be prioritized before unrelated
  nodes by the scheduler/validator contract).
- **State:** an environment `E` maps `(nodeId, port)` to a value.
- **Node evaluation:** when all inputs of node `n` are available in `E`, `n`
  evaluates once to its output value; outputs are written to `E`.
- **Graph result:** graph outputs are the selected refs evaluated in `E`.

No node in this subset mutates external state. Re-evaluating the same validated
module with the same inputs yields the same result or the same error.

## 4. Operational rules (selected subset)

Notation: `E ⊢ ref ⇓ v` means ref resolves to value `v`. `E ⊢ node ⇓ v` means
node produces output `value = v`.

### 4.1 Constants and inputs

- `core.const` (`i32`/`bool`): no inputs; `E ⊢ const(value=x) ⇓ x`.
- `core.input`: value supplied by caller input map for graph input name; missing
  or wrongly typed input is `nova.validation.invalid_input`.

### 4.2 Boolean operations (pure)

For `b,b1,b2 : bool`:

- `core.bool.not(value=b) ⇓ ¬b`
- `core.bool.and(left=b1,right=b2) ⇓ b1 ∧ b2`
- `core.bool.or(left=b1,right=b2) ⇓ b1 ∨ b2`
- `core.bool.select(condition=c, if_true=t, if_false=f)` where `c:bool` and
  `t,f` have same type `T`: `⇓ t` if `c=true`, else `⇓ f`.

### 4.3 i32 checked arithmetic (pure)

Let `a,b` be i32 values. Let `Z = a op b` in mathematical integers.

- `core.i32.add.checked(a,b) ⇓ Z` if `-2^31 <= Z <= 2^31-1`, else error
  `nova.execution.overflow`.
- `core.i32.sub.checked(a,b) ⇓ Z` if in range, else overflow.
- `core.i32.mul.checked(a,b) ⇓ Z` if in range, else overflow.
- `core.i32.div.checked(a,b)`:
  - if `b == 0`: error `nova.execution.divide_by_zero`;
  - if `a == -2^31 and b == -1`: error `nova.execution.overflow`;
  - else `⇓ trunc_toward_zero(a/b)` (i32).
- `core.i32.rem.checked(a,b)`:
  - if `b == 0`: error `nova.execution.divide_by_zero`;
  - if `a == -2^31 and b == -1`: `⇓ 0` (checked remainder case in Core contract);
  - else `⇓ a - trunc_toward_zero(a/b) * b`.

### 4.4 i32 wrapping arithmetic (pure)

For wrapping ops, result is the mathematical integer result mapped into i32 by
two's-complement wrapping modulo `2^32`:

- `core.i32.add.wrapping(a,b) ⇓ wrap32(a+b)`
- `core.i32.sub.wrapping(a,b) ⇓ wrap32(a-b)`
- `core.i32.mul.wrapping(a,b) ⇓ wrap32(a*b)`

`wrap32(x)` is the unique i32 value congruent to `x mod 2^32` in `[-2^31,2^31-1]`.

### 4.5 i32 comparisons (pure)

- `core.i32.eq/ne/lt/le/gt/ge(left=a,right=b)` produce bool by the corresponding
  mathematical integer comparison.

## 5. Errors (subset)

Errors are fail-closed `NovaError` values. Relevant codes/categories:

| Condition | Code | Category |
|---|---|---|
| malformed/unknown field/shape/type/ref/cycle | `nova.validation.invalid_input` | validation |
| checked arithmetic overflow / MIN/-1 div overflow | `nova.execution.overflow` | execution |
| integer division/remainder by zero | `nova.execution.divide_by_zero` | execution |

A validation error rejects the module before execution result is produced.

## 6. Purity/capability rule (subset)

The operations listed in sections 4.1-4.5 are pure in this subset: they do not
declare effects and do not accept a `capability` field. Supplying a capability
to a pure op is invalid.

## 7. Determinism statement

For the subset above, given the same validated module and same inputs:

- evaluation order is deterministic;
- pure op results are deterministic;
- checked failures occur at the same operation with the same error code/category;
- graph outputs are identical.

This is an operational semantics statement for the reference contract, not a
mechanized proof.
