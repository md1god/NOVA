# NOVA semantic rules (U1-2)

**Status:** design specification / semantic freeze draft (v0.1 line).
**Scope:** control flow, functions, modules, typed errors, memory semantics, and determinism.
**Authority:** this document describes the behavior implemented by the v0.1 reference validator/interpreter (`src/nova/core.py`, `src/nova/text.py`, `src/nova/errors.py`, `src/nova/loops.py`, `src/nova/regions.py`) and the draft spec (`spec/NOVA-IR-v0.1.md`). Where this document and code disagree, that is a bug to resolve; this document does not invent new semantics.

Normative words MUST/SHOULD/MAY are used in the same sense as the spec.

## 1. Modules

A NOVA module is a JSON object (or NOVA Text lowered to the same object) with:
- `format`: MUST be `"nova.graph/0.1"`.
- `module`: optional module name.
- `graphs`: non-empty array of graph objects.

The module schema is closed: unknown top-level fields are rejected. Graph and node schemas are also closed (`name/nodes/outputs/capabilities/requires/ensures/adjusted_only` for graphs; `id/op/version/inputs/outputs/attributes/capability` for nodes).

A graph contains named nodes and named graph outputs. Graph output references use `node_id.value`. Node ids are unique within a graph; graph names are unique within a module.

Module loading is bounded/fail-closed:
- module JSON/file/text size is bounded (`MAX_MODULE_BYTES`, 64 MiB);
- JSON parsing rejects duplicate object keys, non-finite numbers, invalid constants, and malformed UTF-8;
- NOVA Text parsing is line-oriented, rejects unknown statements, and bounds source size / physical lines / literal size / repeat expansion.

There is no module import/linking system in v0.1. A module is the unit of validation and execution.

## 2. Functions and composition

NOVA v0.1 has no first-class user-defined function-call operation. Reusable computation is expressed as named graphs inside one module.

Graph composition is explicit and static:
- entry execution selects a graph by name (`graph_name` argument) or defaults to `main` when present, otherwise the first graph;
- `core.loop.fold` names a body graph (`attributes.body`);
- `core.region.if` names `then` and `else` graphs.

These graph references are control-flow/composition edges, not data dependencies. They are validated statically:
- referenced graphs must exist;
- body/region graph inputs must match the supplied scalar argument names and types exactly;
- body/region graph outputs must expose exactly the declared scalar `value`;
- body/region graphs may not declare `capabilities`, `requires`, or `ensures`.

Arguments are passed as explicit values by name; there are no implicit captures, closures, variadic arguments, or dynamic dispatch. A graph return is its named output mapping, produced from node outputs.

## 3. Control flow

### 3.1 Base execution model

The base Core Graph is a directed acyclic dataflow graph. A value edge (`node_id.output_name`) is a dependency: a consumer executes only after the producer value exists.

Validation rejects dependency cycles. Execution uses Kahn's algorithm over the dependency graph; ready nodes are ordered deterministically (see Determinism).

### 3.2 Value selection (not control flow)

`core.bool.select` chooses one of two already-available values by a bool condition. It is a pure value operation; both input values are ordinary graph dependencies and are not lazily evaluated by the select node.

### 3.3 Conditional regions (`core.region.if`, experimental)

`core.region.if` evaluates exactly one of two explicitly named pure regions.

Contract:
- inputs: `condition: bool` plus zero or more scalar arguments (`bool`, `i32`, `i64`, `f64`);
- attributes: exactly `then` and `else` (graph names);
- output: exactly one scalar `value`, same type in both branches and in the node declaration.

Semantics:
- evaluate `condition`;
- select `then` when condition is true, otherwise `else`;
- execute only the selected branch graph with the explicit argument bindings;
- the node result is the selected branch graph's `value` output.

Restrictions/fail-closed rules:
- region graphs must exist and be well-formed;
- region inputs/outputs must match the node signature exactly by name and type;
- region nodes may produce only scalar bool/i32/i64/f64 values;
- nested loops and effects are rejected inside conditional regions;
- region graphs may not declare capabilities or contracts;
- region graph references must be acyclic and nested conditional depth is bounded (`MAX_NESTED_REGION_DEPTH = 16`).

Selected-region work is charged cumulatively per run (`Limits.max_region_work`) before executing the selected branch.

### 3.4 Bounded loops (`core.loop.fold`, experimental)

`core.loop.fold` is a bounded data-dependent fold over scalar state.

Contract:
- attributes: exactly `body` (graph name), `max_iters` (integer 1..1_000_000_000), `result` (state name);
- inputs: one or more scalar state variables (`bool`, `i32`, `i64`, `f64`), matching body `core.input` nodes by name and type;
- output: one scalar `value` whose type equals the selected result state.

Body graph contract:
- outputs must include `continue: bool`;
- may include `next_<state>` for declared state variables only;
- omitted `next_<state>` carries that state value forward unchanged;
- body may not declare capabilities or contracts, may not contain loops, and may not contain/reach array/statistical/stream/tensor operations;
- body values are scalar only.

Semantics:
1. initialize state from node inputs;
2. evaluate body on current state;
3. if `continue` is false, return `state[result]`;
4. if the iteration limit has already been reached, fail with `nova.resource.iteration_limit_exceeded` (the limit is never a silent truncation);
5. otherwise update only supplied `next_*` values and repeat.

The loop performs at most `max_iters` advances and always terminates by returning or by raising a typed error.

### 3.5 Contracts (`requires` / `ensures`)

Graphs may declare:
- `requires`: list of bool node ids (preconditions);
- `ensures`: list of bool node ids (postconditions).

Rules:
- entries must exist, be bool nodes, and not be duplicated;
- a failed `requires` aborts execution with `nova.execution.precondition_failed` (including node id);
- a failed `ensures` aborts after all graph nodes have run and before outputs are returned with `nova.execution.postcondition_failed`;
- contracts never change a successful result.

Scheduling rule: nodes required by preconditions (and the precondition nodes themselves) are prioritized before unrelated nodes so a failed precondition is reported before later unrelated failures.

Contracts are runtime checks for the executed inputs, not proofs.

## 4. Typed errors

Errors are represented as `NovaError` with stable machine-readable fields:
- `code`: stable string (for example `nova.validation.error`, `nova.execution.divide_by_zero`);
- `category`: stable category (`validation`, `execution`, `capability`, `resource`, `cancellation`, `unsupported`);
- `message`: human-readable, non-normative;
- `payload`: JSON-safe structured details (fixed per code where applicable).

`NovaError.to_dict()` is the machine-readable shape. `hint_for_code(code)` provides a non-normative fix hint.

Error-handling rules:
- fail closed: invalid structure, unknown ops/fields, type mismatches, missing/revoked/mismatched capabilities, budget/limit exhaustion, cancellation, and unsupported features raise typed errors;
- no unknown operation may be guessed or substituted;
- missing/invalid inputs are validation/execution input errors as defined by the validator/runtime path;
- resource exhaustion is reported as `resource` errors (`step/work/cell/region-work/iteration` limits); it is never surfaced as a normal result;
- cancellation is cooperative and checked at safe points; cancelled runs fail with `nova.cancellation.cancelled`.

The stable contract is `code` + `category` (+ payload shape). Message text may evolve.

## 5. Memory semantics

NOVA v0.1 execution is value-oriented.

- Values are immutable program values (bool, integers, f64, str, bytes, f64 arrays, and other declared value types supported by operations).
- There is no user-visible mutable heap, pointer arithmetic, aliasing, or in-place mutation in graph semantics.
- Node outputs are produced once and stored in the execution environment keyed by `(node_id, output_name)`; consumers read those stored values.
- `core.input` binds caller-supplied values; constants are normalized/validated at load/validation time as applicable.
- Arrays are immutable values. Operations that conceptually "append" or transform arrays return new values; they do not mutate an existing array value.
- f64 values are finite IEEE-754 binary64 values at the NOVA boundary; non-finite results/inputs are rejected. Array/bytes constants are normalized through runtime validators.

Resource/memory limits are explicit:
- validation limits bound graph/module size and selected static costs (`Limits`);
- execution budgets bound steps, work, retained result cells, and selected region work (`Budget`, `max_region_work`);
- `max_cells` accounts for retained node results (1 per scalar, 1 per array element) over the run; loop body iterations are bounded by remaining cells and body results do not accumulate across iterations.

Capability handles are runtime authority tokens, not graph-memory objects. They may carry an external handler; release is deterministic/idempotent and fail-closed for authority checks.

## 6. Determinism

NOVA execution is deterministic for a fixed module, selected graph, inputs, granted capabilities/handlers, limits/budget, and cancellation schedule.

Determinism rules:
- graph node order is deterministic: Kahn topological order with `requires`-root priority, tie-broken by smallest node id;
- conflicting effects of the same kind MUST have an explicit ordering dependency, otherwise validation fails;
- no implicit concurrency is performed by the reference interpreter;
- no implicit numeric conversion is performed; conversions are explicit operations;
- unknown fields/ops/versions are rejected rather than interpreted.

Numeric determinism (NOVA-Science draft):
- only finite f64 values are accepted/produced;
- only correctly rounded primitives are in the f64 core (`+ - * /`, sqrt); no transcendental f64 ops in this extension;
- sums use exact-rounded summation (`math.fsum` semantics), independent of element order;
- random operations use the specified SplitMix64 PRNG and rejection/Fisher-Yates rules, seeded as specified.

The determinism claim is limited to specified semantics and supported backends. Backends that cannot preserve specified behavior must reject/fallback per conformance rules; differential evidence is not an exhaustive proof.

