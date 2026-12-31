# Formal semantics for a stable Core subset (U12-5)

Status: normative for the subset named below, descriptive of current NOVA Core behavior (`nova.core`, `nova.pybackend`) as of 2026-12-31. This document does **not** freeze Core v1 and does **not** claim formal verification of the full implementation.

## 1. Scope

This document defines a small-step-observable / big-step evaluation semantics for a stable, deterministic, pure Core subset of `nova.module/0.1` graph modules.

Included subset:
- Module envelope: JSON object with closed keys `format`, `module`, `graphs` and `format = "nova.module/0.1"`.
- Graph envelope: closed keys `name`, `nodes`, `outputs`, `capabilities`, `requires`, `ensures`, `adjusted_only`.
- Node envelope: closed keys `id`, `op`, `version`, `inputs`, `outputs`, `attributes`, `capability`.
- Pure nodes with no declared effects/capability use: `core.input`, `core.const.*`, integer/bool/str pure primitive operations registered in `nova.core.OPS` whose `OP_EFFECTS` entry is absent, and pure `core.bool.select`.
- Value types used by this subset: `i32`, `i64`, `u64`, `bool`, `str`, `f64`, `f64[]`, `bytes` (type syntax and validation rules as implemented).
- Deterministic graph evaluation, output binding, and fail-closed validation/runtime errors.

Excluded (out of scope for this subset semantics): effectful/source operations (`core.i32.trace`, `core.clock.now_ms`, `core.random.u64`, `core.file.read.bytes`), capability grant/revocation lifecycle beyond syntactic presence, host I/O, async/await runtime semantics, floating statistical operations' numerical oracle proofs, loops/regions beyond their syntactic existence, WASM/compiled-backend equivalence proof, concurrency, randomness, and any non-Core language layer.

## 2. Abstract syntax

A module is:

```text
M ::= { format: "nova.module/0.1", module: Ident, graphs: [G, ...] }
G ::= { name: Ident, nodes: [N, ...], outputs: { x: Ref, ... }, ... }
N ::= { id: Ident, op: OpName, version: "0.1", inputs: I, outputs: O, ... }
Ref ::= "nodeId" | "nodeId.port"
```

`Ident` is an ASCII identifier (`[A-Za-z_][A-Za-z0-9_]*`). Object member names are unique; duplicate JSON object keys are invalid. Unknown object fields are invalid (closed schema).

## 3. Semantic domains

```text
V ::= i32(n) | i64(n) | u64(n) | bool(b) | str(s) | f64(x) | f64[](xs) | bytes(bs)
E ::= NovaError(code?, category?, message)
```

- `i32(n)`: integer `n` with `-2^31 <= n <= 2^31 - 1`.
- `i64(n)`: integer `n` with `-2^63 <= n <= 2^63 - 1`.
- `u64(n)`: integer `n` with `0 <= n <= 2^64 - 1`.
- `bool(b)`: `b in {true,false}`.
- `str(s)`: Unicode string value (JSON string form in serialized module/input).
- `f64(x)`: finite IEEE-754 binary64 number; `NaN`, `+Inf`, `-Inf` are invalid.
- `f64[](xs)`: finite sequence of `f64` values; nested arrays are invalid; length is bounded by `Limits.max_array_length`.
- `bytes(bs)`: finite sequence of byte values `0..255`; length bounded by `Limits.max_array_length`.

No value contains an unspecified trap representation. Invalid values are not representable as successful NOVA results.

## 4. Typing and input binding

For a graph `G` with declared input nodes `inp(x:T)`, an input environment `Sigma` is valid iff:

1. `Sigma` is a mapping from declared input names to values.
2. Every declared input name is present in `Sigma`.
3. No unknown input name is present in `Sigma`.
4. Every provided value conforms to the declared NOVA type (`check_input_value`):

```text
Sigma(x) : T    for each declared input x:T
------------------------------------------ (Input-Ok)
G |- Sigma
```

Any violation produces a fail-closed validation `NovaError`; execution does not continue with partial bindings.

Type checking for node inputs is structural and registry-driven. For a registered op `op` with schema `(names, arg_types, ret_type)`, each argument reference must resolve to a previously available node output of the expected type. A type mismatch, missing ref, unknown op, or arity mismatch is a validation/runtime error as implemented by the closed registry.

## 5. Evaluation

Evaluation is defined over a graph with valid module structure and acyclic data dependencies.

### 5.1 Environments

- `Sigma` : input bindings (`name -> V`).
- `Rho`   : node output store (`nodeId.port -> V`).

### 5.2 Constants

```text
N = const node with type T and literal/value v,   v : T
-------------------------------------------------------- (Const)
Rho |- N => Rho[node.value := v]
```

### 5.3 Pure primitive call

For a pure op `f` with no effects and argument refs `r1..rk`:

```text
Rho(r1)=v1 ... Rho(rk)=vk    [[f]](v1,...,vk) = v
--------------------------------------------------- (Call-Pure)
Rho |- id : T = f(r1,...,rk) => Rho[id.value := v]
```

Where `[[f]]` is the operation's total-on-valid-inputs semantic function. If the semantic function is undefined for the given valid-typed values (e.g. integer overflow for checked arithmetic, division by zero, invalid domain), evaluation fails closed with `NovaError`.

### 5.4 Bool select

```text
Rho(c)=bool(true)   Rho(t)=v   Rho(e)=w    v,w same NOVA type
-------------------------------------------------------------- (Select-T)
Rho |- core.bool.select(c,t,e) => Rho[id.value := v]

Rho(c)=bool(false)  Rho(t)=v   Rho(e)=w    v,w same NOVA type
-------------------------------------------------------------- (Select-F)
Rho |- core.bool.select(c,t,e) => Rho[id.value := w]
```

`core.bool.select` is pure and returns one of its data inputs; it does not require an effect capability.

### 5.5 Graph execution

A graph is executed by evaluating nodes in dependency order (topological order over node refs). Because the graph is acyclic and every ref resolves to a known node output:

```text
G |- Sigma    nodes evaluated in topo order producing Rho*
---------------------------------------------------------- (Graph-Ok)
exec(G,Sigma) = { y := Rho*(ref_y) | y:ref_y in outputs(G) }
```

The result contains only declared graph outputs. Intermediate node values are not exported.

## 6. Error semantics (fail closed)

There is no partial success result. Any validation or runtime failure yields an error:

```text
G |- Sigma fails validation                    => error
Rho |- N evaluation undefined / rejected       => error
budget/limit exceeded                          => error
```

Properties:
- **No partial graph result:** on error, `exec` does not return an output mapping.
- **Closed schema:** unknown fields/ops/versions are rejected, never ignored.
- **Deterministic error class:** the same invalid input/program/budget condition produces a `NovaError` (class/category/code as implemented; message text is diagnostic and not a semantic equality key unless explicitly stated by a contract).
- **No silent coercion:** values are not implicitly converted across incompatible types.

## 7. Determinism

For the pure subset, evaluation is deterministic:

```text
If G, Sigma, and Limits/Budget are identical and no effectful/source op is used,
then exec(G,Sigma) produces the same success value or the same fail-closed error class.
```

Nondeterminism sources are excluded from this subset: clock reads, random reads, file reads, host scheduling, and external I/O. Floating operations included in this subset must follow the implemented finite-f64 rules; NaN/Inf are rejected rather than propagated as success values.

## 8. Budgets and limits

Validation limits (`Limits`) and execution budgets (`Budget`) are separate fail-closed controls.

- `Limits` bound structural/validation cost (sizes, depths, node counts, etc.).
- `Budget.max_steps` bounds executed graph nodes.
- `Budget.max_work` bounds estimated work units.
- `Budget.max_cells` bounds retained result cells.

Exceeding a limit/budget aborts evaluation with `NovaError`; it is not a truncation.

## 9. Soundness boundary / non-claims

This document is a semantics specification for the named subset. It does **not** claim:
- machine-checked proof that `nova.core` or `nova.pybackend` conforms to this semantics for all programs;
- full Core v1 semantics freeze;
- equivalence across interpreter, compiled Python, WASM, browser, or native backends beyond separately evidenced tests;
- security isolation, memory safety of host runtimes, or correctness of effectful/host-dependent operations;
- correctness of statistical/numeric algorithms beyond their own contracts/tests.

Implementation conformance for this subset is evidenced by executable tests and conformance vectors, not by this document alone.

## 10. Conformance mapping

The following implementation surfaces correspond to this semantics:

| Semantic rule | Implementation surface | Evidence |
|---|---|---|
| Closed module/graph/node schema | `nova.core.MODULE_KEYS`, `GRAPH_KEYS`, `NODE_KEYS`, validation | `tests/test_core.py`, conformance vectors |
| Duplicate JSON key rejection | `nova.core._unique_json_object` | `tests/test_core.py` |
| Input binding / missing / unknown / type | `check_input_value`, `bind_inputs` | `tests/test_core.py`, conformance invalid-input cases |
| Pure op registry / typing | `nova.core.OPS` | `tests/test_core.py`, `tests/test_conformance.py` |
| Deterministic fail-closed execution | `execute_module`, `NovaError` | `tests/test_error_taxonomy.py`, conformance cases |
| Budget/limit fail-closed | `Limits`, `Budget`, `_charge_region_work` | `tests/test_limits.py`, runtime tests |

This table is evidence mapping, not a completeness proof.



