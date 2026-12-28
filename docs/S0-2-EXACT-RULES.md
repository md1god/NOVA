# S0-2 Exact Rules (as implemented today)

Status: draft working note for S0-2 (docs/tests slice).  
Scope: control flow (loops/regions), memory/budgets, errors, and serialization/canonical JSON/receipts.  
Rule source of truth for this note: current implementation in `src/nova/core.py`, `src/nova/loops.py`, `src/nova/regions.py`, `src/nova/errors.py`, `src/nova/receipt.py`, `src/nova/obs.py`, and the draft spec `spec/NOVA-IR-v0.1.md` (sections 5, 6, 9-11, 19, 21). This note does **not** freeze semantics and does **not** change code.

## 0. Normative vocabulary used here

- **Implemented today**: behavior enforced by the current reference code/tests.
- **Spec-draft**: stated in `spec/NOVA-IR-v0.1.md` but not a frozen/accepted contract unless also enforced and evidenced.
- **Gap**: required by S0-2 success criterion or by the draft RFC direction but not fully specified/enforced as a cross-backend normative rule today.
- **Fail closed**: invalid/unsupported/exceeded-limit cases are rejected with an error (or verification problem), never silently accepted or truncated.

## 1. Control flow (exact rules as implemented)

### 1.1 Validation-time graph/control structure
- A module MUST be a JSON object with `format == "nova.graph/0.1"` and only known module fields (`format`, `module`, `graphs`). Unknown module/graph/node fields are rejected (`core.validate_module`).
- Graph/node identifiers are non-empty strings bounded by `Limits.max_identifier_length` (default 256). Duplicate graph names and duplicate node IDs are rejected.
- Validation rejects unknown ops/versions, bad input/output declarations, missing producers, type mismatches, and dependency cycles. Topological order is Kahn's algorithm with deterministic priority: nodes in `requires` dependency closure first, then lexical node id.
- Conflicting effect kinds on the same resource/effect kind MUST have an explicit ordering dependency; otherwise validation fails (`Graph ... without an explicit ordering dependency`).

### 1.2 Conditional region `core.region.if` (experimental, implemented)
Source: `src/nova/regions.py`, `src/nova/core.py`, spec ?21.

- Attributes: exactly `then` and `else` (non-empty graph names).
- Inputs: MUST include `condition: bool` and zero or more scalar arguments. Declared node output is exactly one scalar `value` (`bool|i32|i64|f64`).
- Both referenced regions are statically validated before execution. Each region MUST:
  - exist and be an object graph;
  - declare no `capabilities`, no `requires`, no `ensures`;
  - contain only scalar-producing nodes (`bool|i32|i64|f64` values);
  - contain no `core.loop.fold`, no `core.i32.trace`, and no other effectful op (effectful ops are rejected by normal validation/capability rules);
  - have `core.input` nodes matching the conditional's non-condition arguments by **name and type** exactly;
  - expose exactly one graph output named `value` referencing `node_id.value`;
  - return the same scalar type as the other region and the conditional node.
- Region graph references are static control-flow edges. Recursive conditional-region reference cycles are rejected. Maximum conditional nesting depth is 16 (module-wide check, `MAX_NESTED_REGION_DEPTH = 16`).
- Execution: condition is evaluated once. Only the selected branch (`then` when true, `else` when false) executes. The unselected branch is not evaluated (lazy execution). A runtime error in the unselected branch does not occur; a runtime error in the selected branch propagates.
- Region values are lexically isolated: only declared inputs and values defined in the region are visible. Parent values cross only via explicit arguments; result crosses only via `value`.
- This is **not** the general Core v1 control-flow model (no multi-result regions, no effects, no nested loops inside regions, no general region ABI).

### 1.3 Bounded loop `core.loop.fold` (experimental, implemented)
Source: `src/nova/loops.py`, `src/nova/core.py`, spec ?19.

- Attributes: exactly `body` (graph name), `max_iters` (int), `result` (state name).
- `max_iters` MUST be an integer in `1..1_000_000_000` (`MAX_ITERS_LIMIT`). `0` is rejected at validation (gap vs RFC candidate that discusses `N=0`).
- Loop inputs are the initial state. State types allowed: scalar `bool|i32|i64|f64` only. Loop MUST have at least one state input and declares one scalar `value` output.
- Body graph MUST exist; its nodes must be well-formed objects; body MUST NOT declare capabilities/requires/ensures; body MUST NOT contain nested `core.loop.fold`; every body node output type MUST be scalar `bool|i32|i64|f64`.
- Body `core.input` node IDs/types MUST match loop state inputs by name and type exactly.
- Body outputs MUST include `continue` (`bool`) and MAY include `next_<state>` only for declared state variables. Every output reference is `node_id.value` to an existing body node with the expected type.
- `result` MUST name a declared state variable and the loop output type MUST equal that state's type.
- Execution semantics (body-first in current implementation, **not** RFC pre-test form):
  1. evaluate body on current state (`charge()` pre-check happens before each evaluation);
  2. if `continue` is not `true`, return current state's `result` (no state advance);
  3. if `advance == max_iters` (an advance has already happened `max_iters` times in this run's counting), raise `NovaError("{where}: iteration limit of {max_iters} reached while the loop still continues.")`; never truncate;
  4. otherwise update state for supplied `next_<state>` outputs and retain omitted state variables unchanged, then repeat.
- The loop is bounded and deterministic given deterministic body semantics. Body graphs cannot declare capabilities/contracts or contain loops/arrays.

### 1.4 Deterministic ordering / selected-graph rule
- When no graph is named, `default_graph_name` selects `main` if present, else the first graph (`core.default_graph_name`).
- Effectful operations of the same effect kind require explicit dependency ordering (validated). Independent pure nodes are scheduled by deterministic topo order, not by incidental runtime scheduling.

## 2. Memory / budgets / resource limits (exact rules as implemented)

### 2.1 Validation-time structural limits (`Limits`, default)
Source: `core.Limits`.

- `max_graphs = 64`
- `max_nodes_per_graph = 100_000`
- `max_total_nodes = 250_000`
- `max_identifier_length = 256`
- `max_capabilities_per_graph = 64`
- `max_array_length = 1_000_000` (arrays / f64 constants/inputs)
- `max_permutations = 100_000`
- `max_permutation_work = 20_000_000` (permutations/resamples x sample size x columns as applicable)

Limits are enforced before/during validation as applicable and fail closed with `NovaError`.

### 2.2 Runtime execution budget (`Budget`, interpreter-only)
Source: `core.Budget`, `core.execute_module`.

- `Budget` fields: `max_steps`, `max_work`, `max_cells` (`None` = unbounded for that dimension).
- Budget is checked by the **reference interpreter** (`execute_module`) only. It is not wall-clock/CPU/OS isolation. The Python backend does not enforce `Budget`. The browser verifier has its own fixed caps (see gaps).
- `steps`: incremented for every executed graph node across the run, including nodes in selected nested conditional regions and loop bodies. Exceeding `max_steps` raises `NovaError("Node {id}: step budget of {n} exceeded.")`.
- `work`: base 1 per executed node, plus argument/resampling work (`_work_units`) for ordinary ops; loop body pre-check charges body node count before an iteration starts to avoid starting an iteration that cannot fit. Exceeding `max_work` raises `NovaError("Node {id}: work budget of {n} exceeded.")`.
- `cells` ("memory budget"): counts 1 per scalar result and `len(result)` per array/tuple result, summed over all results retained by the interpreter run (peak held until run end). Exceeding raises `NovaError("Node {id}: memory budget of {n} cells exceeded.")`.
- Loop body execution receives a derived budget with `max_cells = budget.max_cells - cells` (remaining cells). Body results do not accumulate across iterations in the interpreter's outer cell accounting (the body runs as a nested execution with remaining-cell limit).
- Conditional regions execute as nested graph executions sharing the run's budget state; when `max_cells` is set they receive remaining cells (`budget.max_cells - cells`).

### 2.3 Memory/value model (implemented boundary)
- Values are Python/runtime values validated by type/range: bool is strict `bool`; integer ranges are checked (`i32/i64/u32/u64`); f64/f64[] normalized through `numeric` helpers (finite numbers only for f64 constants/inputs as enforced).
- No ownership/aliasing/lifetime system is implemented. "Memory budget" means interpreter cell-count accounting only; it is not a general heap/ownership model.
- Arrays are materialized values (lists/tuples in runtime paths) bounded by validation/input limits and counted by elements in work/cell accounting.

## 3. Errors (exact rules as implemented)

### 3.1 Error type and propagation
- `NovaError` (`src/nova/errors.py`) is the parse/validation/execution error type.
- `NovaError` exposes stable machine-readable `code`, `category`, and JSON-safe `payload` fields through attributes and `to_dict()`; `message`/`str(error)` is diagnostic and non-normative. The accepted-experimental code list and current migration limits are defined in [`docs/ERROR-TAXONOMY.md`](ERROR-TAXONOMY.md). The taxonomy is not frozen: some legacy raise sites still use the default `nova.validation.error`; the Python interpreter and compiled backend share structured codes for cases both execute, while Browser/WASM retain separate error surfaces.
- Validation and execution fail closed by raising `NovaError`; the structured `code`, `category`, and `payload` fields carry the machine-readable error contract, while `message`/`str(error)` remains diagnostic text and is not a stable taxonomy.
- On node execution failure, dependent nodes do not execute on missing outputs because execution stops at the error (interpreter evaluates in topo order and raises).
- Graph output references / input binding / capability checks fail with `NovaError`.

### 3.2 Specific implemented error classes/messages (non-exhaustive but exact where shown)
- Parse/JSON: `Invalid NOVA JSON: ...`; duplicate JSON object key: `Duplicate JSON object key {key!r}`.
- Structural validation: unknown/missing format, unknown fields, unknown op/version, bad types/refs/cycles, duplicate IDs/names, capability mismatches, etc. (messages include graph/node context where available).
- Input binding: missing input, unknown input, wrong type (`... expected i32 ...`, etc.).
- Contracts: precondition failure `Graph {name}: precondition failed: {node_id}.`; postcondition failure `Graph {name}: postcondition failed: {node_id}.`
- Control flow: loop limit `Node {id}: iteration limit of {max_iters} reached while the loop still continues.`; bad body/region structure uses `Node {id}: ...` / `Graph {name}: ...` validation errors.
- Budgets: `step budget of {n} exceeded`, `work budget of {n} exceeded`, `memory budget of {n} cells exceeded`.
- Arithmetic/effects: division by zero, checked overflow/range errors, missing/revoked/wrong-authority capability errors.
- CLI (`nova` / `nova-receipt`): prints `NOVA error: ...` to stderr and exits with code 2 for handled errors; `nova-receipt verify` exits 1 for verification problems and prints `FAIL: ...` lines.

### 3.3 Contract-check semantics
- `requires`/`ensures` are lists of bool node IDs. Validation requires entries exist, be unique, and be bool nodes.
- During execution, required nodes are checked at the point they are evaluated (and scheduling prioritizes requires closure). A false required node aborts with precondition failure. Ensures are checked after all graph nodes execute; false ensure aborts with postcondition failure.
- Runtime `require`/`ensure` passing is execution evidence for that run only; it is not a formal proof.

## 4. Serialization / canonical JSON / receipts (exact rules as implemented)

### 4.1 Module loading / JSON parsing
Source: `core.load_module`.

- Accepts dict, Path, or JSON string. `.nova` path is parsed by `nova.text.parse_text`.
- For a string source, loader may probe a path when it looks like a path; OSError during probing is ignored so long JSON strings are still parseable.
- JSON is parsed with `json.loads(..., object_pairs_hook=_unique_json_object)`; duplicate object keys are rejected with `NovaError`.
- JSON parse/type/recursion/value errors are normalized to `NovaError("Invalid NOVA JSON: ...")` (truncated to 200 chars).
- Top-level JSON value MUST be an object.

### 4.2 Canonical JSON and digests
Source: `receipt.canonical`, `receipt.digest`.

- Canonical JSON is `json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False, ensure_ascii=True)`.
- Canonicalization is used for receipt digests and some internal comparisons. It rejects non-finite floats / non-serializable values as `NovaError("Value is not canonically serialisable: ...")`.
- Digest is `sha256(canonical(value).encode("ascii")).hexdigest()`.

### 4.3 Receipt formats and exact verification rules
Source: `receipt.py`, `docs/PROOF-ARTIFACTS-001.md`.

- Supported formats: `nova.receipt/0.1` (FORMAT), `nova.receipt/0.2` (FORMAT_V2), `nova.receipt/0.3` (FORMAT_V3).
- Common required fields: `graph`, `module`, `inputs`, `result`, `digests`, `backends`.
- `backends` MUST be exactly `["interpreter", "python"]`.
- Unknown receipt fields are rejected. Missing required fields are rejected. Field type checks are strict (graph string non-empty, module/inputs/result objects, etc.).
- Digest keys are exact:
  - v0.1: `module`, `inputs`, `result`
  - v0.2: plus `contracts`
  - v0.3: `module`, `inputs`, `result`, (`contracts` only when ensures exist), `trustedBase`, `assumptions`
- Each digest must equal SHA-256 over canonical JSON of the corresponding field. Mismatch is a verification problem.
- Verification re-executes the embedded module on both backends (`interpreter` = `execute_module`, `python` = `execute_module_compiled`) and compares result digests; for contract receipts it also compares contract verdict digests.
- v0.2 requires a graph with ensures and carries recorded contract verdicts (`ensures`, `verdicts`, `outcome` where outcome is `holds` or `violated`). v0.1 cannot carry contracts.
- v0.3 carries `trustedBase` (`validator`, `numericKernel`, `runtime` with non-empty name/version strings) and `assumptions` for effectful steps. Assumptions must exactly match effectful nodes in graph (node/op/effects/assumption text). v0.3 effectful receipts execute with noop grants (declared authority handles, no real host effect handler) and record the host-effect assumption; external effect output is outside the receipt.
- Contract outcome meaning: `none` = no contracts checked/unchecked; `holds`; `violated`.

### 4.4 OBS archive serialization boundary (adjacent, implemented)
Source: `obs.py`.

- OBS archives (`NOVA-OBS-ARCHIVE/0.1`) are strict data interchange, not NOVA-IR and never executed.
- Reader fails closed on size/depth/shape/key/duplicate violations; enforces exact format/version/constants and record count/id uniqueness.
- Archive/record byte limits are measured on Python compact JSON (`json.dumps(..., ensure_ascii=False, separators=(",", ":"))` / UTF-8 bytes) as documented in code.

## 5. Evidence (this slice)

- Existing implementation tests covering these areas already present: `tests/test_loops.py`, `tests/test_regions.py`, `tests/test_budget.py`, `tests/test_receipt.py`, `tests/test_cli_errors.py`, `tests/test_contracts.py`, `tests/test_contract_receipts.py`, `tests/test_obs.py`, `tests/test_conformance.py`, and backend/browser agreement tests.
- `tests/test_s0_2_exact_rules.py` pins implemented S0-2 rules with one test per rule/contract point:
  - Canonical JSON key order and non-finite rejection.
  - Duplicate JSON key rejection, unknown module/node field rejection, duplicate graph/node identifier rejection, dependency-cycle rejection, and unknown graph-name rejection.
  - Default-graph selection at execution (`main` when present, otherwise the first graph), not only the helper function.
  - Input binding fail-closed rules: missing input, unknown input, mistyped/out-of-range input, and non-finite f64 input.
  - Loop rules: `max_iters` zero rejected (mismatch record), limit fail-closed after `max_iters` advances, zero-advance success when `continue` is false on the first body evaluation, body must declare `continue`, `result` must name a state variable, nested loops rejected.
  - Conditional-region rules: lazy execution of the selected branch, static validation of both branches, malformed unselected branch rejection, branch input name/type mismatch rejection, branch result-type mismatch rejection, capability/effect/nested-loop restrictions, recursive region reference cycle rejection.
  - Structured step/work/cell/iteration-limit budget errors; structured cancellation/overflow/divide-by-zero errors shared by the interpreter and compiled Python backend.
  - Receipt v0.1 digest coverage and unknown-field verification fail-closed.
- Mismatch-report tests in the same file (no runtime change): `max_iters == 0` is rejected (documents RFC pre-test/N=0 mismatch), nested loops are rejected, recursive conditional-region graph cycles are rejected.

## 6. Mismatch report (documented, not fixed here)

| Area | RFC / desired direction | Implemented today | Evidence |
|---|---|---|---|
| Loop form | RFC candidate discusses pre-test `max_advances` and `N=0` case | `core.loop.fold` is body-first; `max_iters` must be integer `1..1_000_000_000`; `0` rejected | `loops.validate` / `loops.run`; `test_loop_max_iters_zero_is_rejected`, `test_loop_limit_is_fail_closed_after_max_state_advances` |
| Loop result on limit | Fail closed, no truncation | Raises `nova.resource.iteration_limit_exceeded` after `max_iters` advances while still continuing | `loops.run`; `test_iteration_limit_error_has_structured_fields` |
| Region scope | RFC leaves broad region model open | Pure scalar-only regions, no effects/loops inside regions, one output named `value`, max nesting depth 16, recursive cycle rejected | `regions.validate` / `validate_graph_nesting`; `test_recursive_region_cycle_is_rejected` |
| Budget portability | S0-2 asks for cross-backend resource policy | Interpreter enforces `Budget`; compiled Python accepts `cancelled` but no `Budget`; browser/WASM have separate surfaces/caps | `core.execute_module`, `pybackend.execute_module_compiled` signatures; no runtime change made |
| Error portability | Stable machine-readable cross-backend taxonomy desired | Python interpreter/compiled backend share structured codes for covered cases; Browser/WASM separate; some legacy sites still default to `nova.validation.error` | `docs/ERROR-TAXONOMY.md`; structured error tests in `test_s0_2_exact_rules.py` |
| Serialization | Canonical/stable interchange; future-proofing | Canonical JSON + SHA-256 digests for receipts/OBS checks; no canonical binary format, no signatures | `receipt.canonical`/`receipt.digest`; receipt tests |

## 7. Explicit gaps / not closed by this slice

1. **No frozen cross-backend control-flow/resource contract.** Interpreter `Budget` is interpreter-only; Python backend does not enforce it; browser verifier uses fixed caps (5,000,000 body/region-node cap) and reports unsupported beyond cap; WASM has no interpreter Budget enforcement. This does not satisfy RFC 001 acceptance gate for a common cross-backend resource policy.
2. **Loop semantics mismatch with RFC candidate.** Implemented `core.loop.fold` is body-first with `max_iters` >= 1; RFC discusses pre-test `max_advances` and allows `N=0` case. No migration/differential contract from fold to pre-test loop is implemented.
3. **Conditional regions remain narrow/experimental.** No multi-result, no effects in branches, no nested loops in regions, no general region ABI/encoding, max nesting depth fixed to 16.
4. **Error taxonomy is accepted-experimental, not frozen or universal.** `docs/ERROR-TAXONOMY.md` defines stable machine-readable `code`/`category`/`payload` fields and the current code set. Migration is incomplete (some legacy sites use the default validation code); Python interpreter/compiled backend share structured codes for overlapping cases, while Browser/WASM keep separate error surfaces.
5. **No canonical binary serialization.** JSON/text interchange only; no canonical binary format, no signed receipts.
6. **No general memory/ownership model.** Only interpreter cell-count budget and structural limits exist.
7. **Scope of the S0-2 task versus a frozen cross-backend contract.** The S0-2 task asks for the rules *as implemented* to be documented with tests and for mismatches to be reported without runtime changes; that documentation-and-pinning scope is satisfied here. This note does not freeze or unify cross-backend semantics (items 1-6 above); freezing a common contract requires separate runtime work and independent review.

