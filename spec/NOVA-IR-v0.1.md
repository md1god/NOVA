# NOVA Core Graph — Draft Specification v0.1

**Status:** Draft for discussion; not frozen.  
**Normative language:** MUST, MUST NOT, SHOULD, and MAY express intended requirements for a conforming v0.1 implementation.

## 1. Scope

This document defines the first proposed execution representation for NOVA. It does not define a physical processor ISA, a complete programming language, or a production binary format.

The base Core Graph model is a typed directed acyclic dataflow graph for straight-line programs. General control-flow regions and branches remain future work. The experimental implementation also includes a bounded scalar loop-fold extension (`core.loop.fold`), described in section 19; that extension is partial and is not yet a frozen Core v0.1 guarantee.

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

When no graph is named, the reference implementations run the graph called `main` if the module has one, otherwise the first graph. (Before this rule they always ran the first graph, which failed on modules whose first graph is a helper such as a loop body.) Receipts always record the graph name they ran.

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
- Floating-point *transcendental* functions (exp, log, trig) and cross-platform reproducibility beyond correctly rounded operations (see section 14 for what is already specified).
- Capability lifecycle and delegation.
- Canonical serialization.
- Operation package governance and trust.
- ABI and foreign-function boundary.
- Debug metadata and source mapping.

## 14. NOVA-Science numeric extension (draft)

This extension adds the types and operations needed to compute and *verify* statistical results.
It is additive: v0.1 programs are unaffected.

**Types.** `f64` (IEEE-754 binary64) and `f64[]` (immutable one-dimensional array of `f64`). Both may be
constants, graph inputs, graph outputs, and operands of `core.bool.select`. JSON integers are accepted
wherever an `f64` is expected and are converted by round-to-nearest-even. `NaN`, infinities, booleans,
and strings are rejected. Arrays are returned as JSON lists.

**Finiteness rule.** No `f64` value is ever NaN or infinite. An operation whose result would be non-finite
(overflow, `x/0`, `0/0`, `sqrt` of a negative number) fails with an error instead.

**Reproducibility rule (normative).** Only correctly rounded primitives are permitted (`+ - * /`, `sqrt`); there are no
transcendental functions in this extension, so conforming implementations must produce bit-identical results.
Sums use an exactly rounded summation (`math.fsum` semantics), independent of element order.

**Implementation-evidence note.** This is the required semantic contract, not a claim that every current executor
has been proven to satisfy it for every binary64 input. The Python interpreter and generated Python backend share
the `numeric.evaluate` implementation for scalar `f64` operations; the browser verifier uses JavaScript number
operations and `Math.sqrt`. An independent 800-digit `Decimal` oracle checks `sqrt` over 12 curated boundaries and
128 deterministic finite inputs (140 bit-pattern vectors). An exact-rational (`fractions.Fraction`) oracle checks
`add`, `sub`, `mul`, `div`, all six comparisons, `neg`, and `abs` over 41 curated pairs and 128 deterministic seeded
pairs (169 unique input pairs; 2,028 JavaScript checks), including signed zeros, subnormals, overflow, underflow
signs, and zero divisors. CI runs both oracle suites on Ubuntu x64 and Ubuntu ARM64 per commit and in the separate
scheduled/manual macOS ARM64 workflow. These finite vectors are differential evidence, not an exhaustive proof;
current run status and limitations are tracked in [AUDIT-BASELINE.md](../docs/AUDIT-BASELINE.md).

**Operations (all pure).**

| Operation | Contract |
|---|---|
| `core.i32.to_f64` | exact conversion |
| `core.f64.{add,sub,mul,div}` | non-finite result or zero divisor is an error |
| `core.f64.{neg,abs,sqrt}` | `sqrt` of a negative value is an error |
| `core.f64.{eq,ne,lt,le,gt,ge}` | comparisons returning `bool` |
| `core.f64a.len`, `get` | `get` checks `0 <= index < len` |
| `core.f64a.append` | returns a new array; bounded by `max_array_length` |
| `core.f64a.sum` | exactly rounded sum |
| `core.f64a.mean` | `fsum(x)/n`, needs `n >= 1` |
| `core.f64a.var.sample`, `std.sample` | two-pass: `fsum((x-mean)^2)/(n-1)`, needs `n >= 2` |
| `core.f64a.min`, `max` | non-empty array |
| `core.f64a.dot` | `fsum` of element products; equal lengths |
| `core.f64a.corr.pearson` | `fsum(xc*yc)/sqrt(fsum(xc^2)*fsum(yc^2))` with centered `xc, yc`, clamped to `[-1, 1]`; needs `n >= 3`, equal lengths, and non-zero variance in both arrays |
| `core.bool.assert` | returns `true`, otherwise fails with "assertion failed" (a contract that fails closed) |
| `core.stats.permutation_test.corr(x, y, permutations, seed)` | two-sided permutation p-value for the Pearson correlation |
| `core.stats.permutation_test.mean_diff(x, y, permutations, seed)` | two-sided permutation p-value for `mean(x) - mean(y)` on the pooled sample |
| `core.stats.p_adjust.bonferroni(p)` | `min(1, p*m)`; every `p` must lie in `[0, 1]` |
| `core.stats.p_adjust.bh(p)` | Benjamini-Hochberg step-up adjusted values, returned in the original order; ties ordered by index |
| `core.f64a.rank(array)` | 1-based ranks, tied values share the mean of the ranks they span (exact half-integers); non-empty array required |
| `core.f64a.corr.spearman(x, y)` | Pearson correlation of `rank(x)` and `rank(y)`; equal lengths required |
| `core.stats.permutation_test.spearman(x, y, permutations, seed)` | Add-one permutation p-value on the rank vectors (equal to `core.stats.permutation_test.corr(rank(x), rank(y), permutations, seed)`); counts as a raw p-value for `adjusted_only` |
| `core.stats.split.discovery(x, holdout_percent, seed)` / `core.stats.split.holdout(x, holdout_percent, seed)` | Seeded discovery/holdout partition. `h = floor(n*percent/100)`; the holdout is the first `h` positions of a SplitMix64 Fisher-Yates permutation of `0..n-1`, the discovery part is the rest; both keep original order. Arrays of equal length are split identically. `percent` in 1..99 and both parts non-empty, else error. Lets a program search on one part and confirm on the other inside a single receipt |
| `core.stats.scan.corr.r(target, matrix, columns)` / `core.stats.scan.corr.p(target, matrix, columns, permutations, seed)` | One family of candidates in one operation. `matrix` is row-major with `len(target)` rows and `columns` (>=1) columns, so its length must equal their product. `.r` returns each column's Pearson r with the target; `.p` returns each column's add-one permutation p-value, column `j` using seed `seed + j` (as `core.stats.permutation_test.corr(column, target, permutations, seed + j)`). Total work `columns x permutations x rows` is bounded by `max_permutation_work`. The family size is the visible `columns` argument and the output length |
| `core.stats.scan.spearman.r(target, matrix, columns)` / `core.stats.scan.spearman.p(target, matrix, columns, permutations, seed)` | As `core.stats.scan.corr.r|p` with rank correlation: `.r` is each column's Spearman r with the target; `.p` is the permutation p-value on the rank vectors, column `j` using seed `seed + j`. Same shape rules, work limit and budget accounting; `.p` is a raw p-value for `adjusted_only` |
| `core.stats.bootstrap_ci.corr(x, y, resamples, seed, alpha)` | Percentile bootstrap interval `[sorted[k], sorted[B-1-k]]`, `k = floor(alpha/2*B)`, for Pearson r, resampling (x, y) pairs: each resample draws `n` pair indices with `below(n)`. A resample with zero variance in either variable is an error (r undefined there). Returns `[lo, hi]` |
| `core.stats.bootstrap_ci.mean_diff(x, y, resamples, seed, alpha)` | Same interval rule for `mean(x) - mean(y)`, resampling each group independently: per resample `len(x)` indices into `x` are drawn first, then `len(y)` into `y`. Returns `[lo, hi]` |
| `core.stats.confirm.bh(p_discovery, effect_discovery, p_holdout, effect_holdout, alpha)` | Four equal-length arrays (one entry per candidate) and `alpha` in (0,1); p-values in [0,1]. Selected = BH-adjusted discovery p <= alpha; with `m` selected, candidate `i` is confirmed (`1.0`) iff selected, `p_holdout[i]*m <= alpha`, and both effects are non-zero with the same sign; otherwise `0.0`. Returns the flags in input order |

**Random numbers.** The only source of randomness is **SplitMix64** seeded by an `i32` (reduced modulo 2^64):
`state += 0x9E3779B97F4A7C15; z = (z ^ z>>30) * 0xBF58476D1CE4E5B9; z = (z ^ z>>27) * 0x94D049BB133111EB; out = z ^ z>>31`
(all arithmetic mod 2^64). Seed 0 yields `0xE220A8397B1DCDAF, 0x6E789E6AA1B965F4, 0x06C45D188009454F, ...`.
A uniform integer in `[0, n)` is drawn by rejection (`limit = 2^64 - (2^64 mod n)`; redraw while `x >= limit`;
result `x mod n`). A shuffle is Fisher-Yates with `i` from `n-1` down to `1`, swapping `i` with `below(i+1)`.

**Permutation tests.** With `B` permutations (`1 <= B <= max_permutations`, `B * n <= max_permutation_work`),
the p-value is `(1 + count) / (B + 1)` where `count` is the number of replicates with
`|stat| >= |observed| * (1 - 1e-12)` (the tolerance only ever makes the result more conservative).
For `corr`, the arrangement of `y` starts as the identity and is shuffled **in place** for each replicate
(it is not reset). For `mean_diff`, the pooled values `x ++ y` are shuffled in place the same way and the
first `len(x)` values form the first group. The observed statistic is computed by the same code path as
the replicates.

**Limits.** `max_array_length` (1,000,000), `max_permutations` (100,000), `max_permutation_work` (20,000,000).

**What this does *not* claim.** A p-value is evidence against a null model, not proof of a hypothesis;
it is only as good as the design that produced the data. Making that design explicit and auditable is the
purpose of the experiment layer planned in `docs/roadmap.md` (Track S).

## 16. Contracts (draft)

A graph may carry `"requires": [node ids]` and `"ensures": [node ids]`. Every entry must name a `bool` node of the
same graph, without duplicates. A `requires` entry aborts the run with `precondition failed: ID` as soon as its
value is not `true`; the scheduler places every node a precondition depends on (and the precondition itself) before
all unrelated nodes, so a failed precondition is reported before later failures. An `ensures` entry is checked after
all nodes have run and before any output is returned (`postcondition failed: ID`). Contracts never change a
result; they only stop it. They are **run-time checks, not proofs**: they hold for the inputs actually executed.
NOVA Text: `require NODE` / `ensure NODE`. Contracts are part of the module, so they are covered by its receipt hash.

## 17. Effect sizes and bootstrap (draft)

- `core.stats.cohens_d(x, y)`: `(mean(x) - mean(y)) / sqrt(pooled variance)` with
  `pooled = ((nx-1)*var(x) + (ny-1)*var(y)) / (nx+ny-2)`; each sample needs at least 2 values; zero pooled variance is an error.
- `core.stats.bootstrap_ci.mean(x, resamples, seed, alpha)`: percentile bootstrap interval, returned as `[low, high]`.
  Each of the `B` resamples draws `n` indices with the SplitMix64 `below(n)` stream (one continuing stream per call), the `B`
  resample means (`fsum/n`) are sorted, and with `k = floor(alpha/2 * B)` the result is `[sorted[k], sorted[B-1-k]]`.
  `0 < alpha < 1`; `B` and `B*n` obey the permutation limits.

## 18. `adjusted_only` (multiple-testing discipline)

A graph may carry `"adjusted_only": true` (NOVA Text: a line `adjusted_only`). The validator then performs a static taint check: results of `core.stats.permutation_test.*`, `core.stats.scan.*.p`, `core.stats.fisher_exact` and `core.stats.chi_square` are *raw p-values*; any node with a raw-p-valued input is tainted too, including a `core.region.if` result when either statically validated branch returns a tainted value. The correction operations `core.stats.p_adjust.bonferroni`, `core.stats.p_adjust.bh` and `core.stats.confirm.bh` produce untainted results. A graph output that depends on a tainted node is a validation error ("carries an unadjusted p-value"). Any other value of the key is an error.

What this guarantees: no declared output exposes a value computed from an unadjusted p-value without passing through an adjustment operation. What it does not: that the family was the right one, that all tests actually run were included in it (a program can still run a test and leave it out of the family), that an adjustment operation is applied to a complete family, or that contract (`require`/`ensure`) nodes do not read raw p-values (they are not outputs and receipts record only their verdicts). It is a guard against accidental p-hacking in a declared program, not a proof of sound inference.

## 19. Bounded scalar loop-fold extension (experimental)

The current Python executors and browser verifier implement an experimental operation, `core.loop.fold`. The browser verifier accepts bounded loops only up to its fixed 5,000,000 body-node evaluation cap; longer replays return `unsupported`. This section records the implemented boundary; it does not freeze the extension as part of the normative Core v0.1 contract.

A loop node names a body graph and declares `max_iters` and a result state name. Its input references initialize the loop state. The body graph's `core.input` node IDs and types MUST match the loop input names and types exactly. The body graph MUST expose `continue: bool`. It MAY expose `next_<state>` for any subset of the declared state variables; every supplied next-state output MUST match that variable's type. A state variable whose `next_<state>` output is omitted retains its current value unchanged.

All nodes in a loop body MUST produce only scalar `bool`, `i32`, `i64`, or `f64` values. Array values and array/statistical operations are not permitted in a loop body. This restriction keeps each body node's work bounded so the reference interpreter's per-node loop budget does not omit variable-cost array and resampling work. Body graphs MUST NOT declare capabilities, `requires`, or `ensures`, and MUST NOT contain another loop.

Execution starts with the supplied state and evaluates the body. If `continue` is false, the loop returns the current state's named result. If `continue` is true and `max_iters` advances have already occurred, execution fails with an iteration-limit error; otherwise the state is updated from the supplied `next_<state>` outputs, while omitted next-state outputs retain their previous values. Thus the loop permits at most `max_iters` state advances and may evaluate the body once more to observe termination. The limit is never a silent truncation.

The reference interpreter charges the body node count on each body evaluation to its optional `max_steps` and `max_work` budgets. Those budgets remain interpreter-only estimates, not wall-clock, CPU, or memory limits. The Python backend does not enforce them. The browser verifier instead enforces its fixed 5,000,000 body-node evaluation cap and reports longer loops as `unsupported`.

## 20. Signed i64 extension (experimental)

The Python executors and browser verifier implement signed 64-bit integer values as an experimental extension. This section records the current implementation boundary; it does not freeze the extension as part of the normative Core v0.1 contract.

- `i64` constants, graph inputs, and graph outputs use the signed range `[-2^63, 2^63-1]`.
- `core.i64.add.checked`, `sub.checked`, `mul.checked`, `div.checked`, and `rem.checked` operate on signed i64 values and fail if the result is outside that range. Division truncates toward zero; remainder has the sign of the dividend. Division and remainder by zero fail. `INT64_MIN / -1` is checked overflow; `INT64_MIN rem -1` is zero.
- `core.i64.eq`, `ne`, `lt`, `le`, `gt`, and `ge` return `bool`.
- `core.i32.to_i64` widens exactly; `core.i64.to_i32.checked` fails if the value does not fit signed i32. There are no implicit conversions.
- The Python reference interpreter and Python backend share `src/nova/int64.py`; they are not independent implementations of i64. The browser verifier uses JavaScript `BigInt` as a separate implementation. Differential browser tests cover arithmetic/overflow, all six comparisons, and both explicit casts.

## 21. Pure conditional-region extension (experimental)

The reference interpreter, experimental Python backend, NOVA Text parser, and browser receipt verifier implement the deliberately narrow operation `core.region.if`. This is an experimental v0.1 extension, not the general Core v1 region/control-flow model, and not a promise that every backend supports conditional regions.

A NOVA Text node uses this form (all on one source line in the current parser):

```nova
answer: i64 = core.region.if(condition: choose, amount: amount, @then: positive, @else: negative)
```

The node inputs consist of a required `condition: bool` reference and zero or more named scalar argument references. The only accepted attributes are `then` and `else`, each naming a graph in the same module. The node exposes exactly one scalar `value` output.

Both named graphs are statically validated before any execution. Each region MUST:
- declare exactly the same named `core.input` signature as the conditional's non-condition arguments, with exactly matching scalar types;
- expose exactly one graph output named `value`;
- return the same scalar type as the other region and the conditional node;
- contain only scalar `bool`, `i32`, `i64`, and `f64` values;
- be pure: no declared capabilities, `requires`, `ensures`, effects, or nested loops. A region MAY contain further pure `core.region.if` nodes, subject to the module-wide maximum nesting depth of 16.

The condition is evaluated once. If it is true, only the `then` region executes; otherwise only the `else` region executes. The unselected region is still statically validated, but its operations are not evaluated. Therefore a run-time failure in an unselected region does not fail the execution; a failure in the selected region propagates and no conditional result is returned.

Region values are lexically isolated: a region can read only its declared inputs and values it defines itself. It cannot implicitly capture values from the parent graph. Every value crossing the boundary is passed as a named input or returned through `value`. Conditional graph references MUST be acyclic; any recursive conditional-region reference is rejected before execution or compilation. The maximum conditional nesting depth, including the initial conditional node, is 16 across a chain of region graphs.

The reference interpreter and experimental Python backend charge selected-region node visits to a cumulative per-run `Limits.max_region_work` cap (default 5,000,000), including shared and nested branches and branches called from loop bodies. The reference interpreter also charges selected-region node visits to its optional step/work budgets and accounts for region-local cells as a temporary peak alongside live parent values. Its `Budget` remains interpreter-only and is not wall-clock or OS isolation. The browser verifier has an independent cumulative 5,000,000 selected-region-node replay cap and reports a larger replay as `unsupported`. The experimental WASM backend computes a conservative static upper bound for selected-region visits (including nested branches and the maximum loop body evaluations) and rejects compilation as unsupported when that bound exceeds `Limits.max_region_work`. It lazily lowers pure `bool`, `i32`, and `i64` conditional regions and MUST execute only the selected branch, propagating its status without evaluating the unselected branch. Conditional regions with unsupported value types, effects, or other unsupported features MUST be rejected at compile time. WASM does not enforce the interpreter's optional `Budget`.

This extension does not change the eager semantics of `core.bool.select`, does not change `core.loop.fold`, and does not implement the separate Core v1 control-flow RFC. General region parameters/yields, multiple results, effects within branches, nested loops, branch-local control flow beyond pure conditionals, and a portable cross-backend resource policy remain deferred.

## 22. Unsigned u64 extension (experimental)

`u64` values use the range `[0, 2^64-1]` for constants, graph inputs, and graph outputs.

- `core.u64.add.checked`, `sub.checked`, `mul.checked`, `div.checked`, and `rem.checked` operate on `u64` and fail with an overflow error if the exact result is outside the range (so `sub` fails when the result would be negative). Division and remainder by zero fail with a divide-by-zero error; division is floor division on non-negative values.
- `core.u64.eq`, `ne`, `lt`, `le`, `gt`, and `ge` return `bool`.
- `core.i64.to_u64.checked` fails if the value is negative; `core.u64.to_i64.checked` fails if the value exceeds `2^63-1`. There are no implicit conversions between `u64` and any other type.
- The reference interpreter, Python backend, browser verifier, and WASM backend implement these operations; the shared Python definition is `src/nova/uint64.py` (see `docs/support-matrix.md` for the backend boundary).

## 23. Unicode strings (experimental)

- `str` constants, graph inputs, and graph outputs are Unicode strings.
- `core.str.eq(left, right) -> bool` is exact code-point equality (no normalization).
- `core.str.normalize_arabic.arabic_1(value) -> str` applies the versioned normalization form `arabic_1`: it maps the alef variants U+0622, U+0623, U+0625, and U+0671 to plain alef U+0627; maps teh marbuta U+0629 to heh U+0647; maps alef maksura U+0649 to yeh U+064A; and removes tatweel (U+0640) and the common Arabic diacritics. The operation is idempotent. It is deliberately narrow: it does not normalize hamza-on-yeh/waw (U+0626, U+0624), Quranic annotation signs (U+0610-U+061A), extended Arabic marks, Persian letter variants, or lam-alef ligatures, and it is not a collation or segmentation facility.
- The Python reference interpreter and Python backend implement `str`; the browser verifier reports `str` graphs as `unsupported` and WASM rejects `core.str.*` (fail-closed).

## 24. Categorical statistics and median bootstrap (experimental)

- `core.stats.fisher_exact(a, b, c, d: i32) -> f64` is the two-sided Fisher exact p-value of the 2x2 table `[[a, b], [c, d]]` using the "probability <= observed" convention with exact integer arithmetic, rounded once to binary64. Negative counts fail. Tables with a zero row or column total fail (a deliberate fail-closed choice). If the exact p-value is positive but underflows to `0.0` in binary64, the operation fails rather than returning a misleading zero.
- `core.stats.bootstrap_ci.median(x: f64[], resamples: i32, seed: i32, alpha: f64) -> f64[]` returns the two-element percentile interval of the bootstrap median. Each resample draws `n` indices with the SplitMix64 stream (`below(n)`); for even `n` the median is the overflow-safe midpoint of the two middle values. `alpha` must lie strictly in `(0, 1)`, `x` must be non-empty, and the shared resampling limits of §14 apply.
- Both operations are implemented by the validator, reference interpreter, and Python backend; the browser verifier and WASM backend report them unsupported. Independent stdlib-only reference code is in `tools/stats_reference_oracle.py`.

## 25. Trace effect

`core.i32.trace(value) -> i32` returns its input unchanged. The node must name a capability whose authority is `Trace.Write` (effect `trace.write`); at execution the host must have granted it, otherwise execution fails with a capability-missing error. When granted, the value is passed to the host's trace handler.
