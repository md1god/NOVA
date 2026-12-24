# NOVA RFC: Core v1 control flow (proposal 001)

**Status: draft; not implemented or accepted.** This proposal does not change the v0.1 graph format or the experimental `core.loop.fold` operation. The v0.1 `core.region.if` prototype now permits pure nested conditional regions up to 16 levels, rejects recursive graph-reference cycles, and still excludes nested loops and effects. It remains narrower than the general Core v1 model: scalar then/else graphs, explicit inputs, and one result. This RFC remains the candidate semantic contract for general Core v1 control flow. See the [Core v1 blueprint](CORE-V1-SEMANTIC-DESIGN.md), [decision register](DECISION_REGISTER.md), and [v0.1 specification](../spec/NOVA-IR-v0.1.md).

## 1. Problem and scope

The v0.1 Core is primarily a typed dataflow DAG. The implementation now has two narrow experiments: a body-first scalar fold (`core.loop.fold`) and a pure scalar conditional (`core.region.if`) that statically validates both named graphs but executes only the selected one. Neither is a general branch, function, or loop system. Core v1 needs a complete control-flow model and state merges without relying on incidental node order or silently evaluating both sides of a branch.

This RFC covers the first structured-control-flow slice only:

- typed regions with explicit parameters and yields;
- conditional selection between two regions;
- pre-test bounded loops with explicit loop-carried state;
- validation, error, and resource-accounting rules required to make those constructs portable.

It does **not** freeze source syntax, a JSON encoding, a binary encoding, a general function/module ABI, recursion, concurrency, or a memory/ownership system. Those remain separate design work.

## 2. Terms and region invariants

A **region** is a separately validated, lexically scoped sequence of Core operations with a signature:

`Region< (P_1:T_1, ..., P_n:T_n) -> (R_1:U_1, ..., R_m:U_m) >`

The notation is explanatory only; it does not define NOVA Text or the wire format.

Candidate invariants:

1. Parameter names and yield names are unique within a region. Node identifiers are unique within their owning region.
2. Every region parameter has exactly one declared type. Every yield refers to a value defined in that region and has the declared result type.
3. A region may reference its own parameters and locally defined values only. There is no implicit capture of parent-region values; values cross a region boundary only through explicit arguments and yields.
4. A region's internal data dependencies are acyclic. A loop is represented by a loop construct, not by permitting a cycle in the ordinary region graph.
5. No region-local value escapes except through a declared yield. No unselected branch value is in scope after a conditional.
6. Type signatures match exactly. There are no implicit conversions at region boundaries.
7. All regions are statically validated, including an unselected conditional branch. Runtime evaluation executes only the selected branch.

The initial control-flow slice should be effect-free. Until effect tokens and partial-effect behavior are specified, regions used by conditionals and loops must not declare capabilities or perform effects. This is a conservative prototype boundary, not a claim that future NOVA regions can never contain effects.

## 3. Conditional regions

Abstract form:

`if condition then region_true(args) else region_false(args) -> results`

Candidate rules:

- `condition` has type `bool`.
- Both regions receive compatible explicit arguments and have exactly the same ordered yield signature: same arity, names/positions as defined by the encoding, and types.
- The condition is evaluated once. If true, only the true region executes; otherwise only the false region executes.
- The selected region's yielded values become the conditional results. Values produced by the other region do not exist in the execution environment.
- An execution-time error in the unselected region is not raised, because that region is not executed. A static validation error in either region rejects the module before execution.
- If the selected region fails, its error propagates. The conditional does not substitute values from the other region or return a partial result.

This makes branch selection observable and avoids eager evaluation masquerading as control flow. It also gives every backend a precise obligation: preserve selected-region execution, not merely compute an equivalent result for pure examples.

## 4. Bounded pre-test loops

Abstract form:

`loop state = initial while condition_region(state) max_advances = N do body_region(state) -> final_state`

Candidate semantics:

1. Evaluate the condition region using the current state.
2. If it yields `false`, return the current state immediately.
3. If it yields `true` and the number of completed state advances equals `N`, raise a loop-limit error. Do not execute another body.
4. Otherwise, evaluate the body region. Its yielded state must match the loop-carried state signature exactly. Replace the current state with that yielded state, increment the advance count, and return to step 1.

Consequences:

- `N` is a maximum number of **state advances**, not a count of condition checks.
- `N = 0` is valid: the condition is evaluated once; a false condition returns the initial state and a true condition raises the limit error without running the body.
- If the condition becomes false immediately after exactly `N` advances, the loop succeeds and returns that state.
- If the condition remains true after `N` advances, the loop fails. It never silently truncates and never returns a state that merely happens to be the last computed value.
- Condition and body regions are pure in this initial slice. Cancellation, error typing, and cross-boundary effect semantics are specified separately before effects are admitted.
- The initial prototype should require a finite, statically declared bound. Dynamic bounds and unbounded loops are deferred until resource accounting and cancellation have a common cross-backend contract.

The condition-first rule is a new candidate construct. It must not be implemented by silently changing the existing experimental `core.loop.fold`, whose current body-first `continue` behavior is documented in the v0.1 specification.

## 5. Errors, validation, and resource accounting

Candidate requirements:

- Validation checks every region's signature, local references, types, region ownership, and control-flow edges before any region executes.
- A wrong branch condition type, unequal branch result signatures, mismatched loop state, duplicate identifiers, an out-of-scope reference, or an invalid yield is a validation error.
- Runtime errors from the selected region propagate unchanged in meaning. The final error representation should use stable typed error codes; message strings are diagnostic text, not the compatibility contract.
- A loop-limit failure is distinct from a body/condition operation error and from cancellation.
- A backend must either preserve the specified behavior or report the construct as unsupported. It must not unroll runtime loops into source text, eagerly execute both branches, ignore limits, or turn a failure into a successful partial result.
- A deterministic resource model must charge condition and body evaluation. The precise unit (node visits, weighted work, fuel, or a combination) remains to be selected, but all implementations must agree on when a limit is reached for the same declared policy.
- Resource-limit failure must happen before work that would exceed the limit. It must not return a truncated result as though the program succeeded.

The current interpreter's optional `Budget` is not this common policy: it is interpreter-only and does not constrain the Python backend or browser verifier. The current browser loop cap is also implementation-specific. Neither should be described as Core v1 resource semantics.

## 6. Alternatives and trade-offs

A flat control-flow graph with basic blocks and block arguments is conventional and maps naturally to many compiler infrastructures, but dominance and edge validation are more complex for the first reference implementation.

Structured regions make lexical scope, yields, source mapping, and branch-local values easier to validate. They may later be lowered to a flat CFG for optimization. This RFC therefore favors structured regions as an initial experiment, while leaving the internal compiler representation open.

Eager conditional evaluation was rejected for this slice because it would execute operations from a branch that the program did not select. A source-level unrolling model was rejected for runtime loops because it confuses compile-time expansion with data-dependent execution and makes resource accounting misleading.

## 7. Compatibility with v0.1

- The v0.1 graph schema and existing operation meanings remain unchanged.
- The experimental `core.loop.fold` keeps its current semantics and restrictions. It is not retroactively redefined as a pre-test loop.
- A v1 control-flow encoding must carry an explicit semantic/version identity. A backend that does not support it must reject it as unsupported.
- Migration from `core.loop.fold` must be demonstrated with differential fixtures. Where the body-first and pre-test forms cannot be translated without changing observable behavior, migration must be explicit rather than automatic.
- The experimental v0.1 `core.region.if` subset is documented separately in the v0.1 specification; it does not make general Core v1 branches, functions, or v1 loops supported.

## 8. Required conformance matrix

| Area | Positive case | Negative or boundary case |
|---|---|---|
| Conditional selection | true and false choose their respective yields | non-bool condition |
| Lazy execution | an invalid-at-runtime operation in the unselected branch is not executed | same operation selected and its error propagates |
| Static validation | both branches validate before execution | malformed unselected branch rejects the module |
| Branch signatures | same multi-value result signature | differing arity or result types |
| Region scope | arguments and local values resolve | parent value used without an explicit argument |
| Yields | each result is yielded exactly once under the chosen encoding | missing, duplicate, or wrong-typed yield |
| Loop initial state | false condition returns initial state | malformed condition signature |
| Zero advances | false condition returns initial state | true condition raises limit without body execution |
| Exact bound | condition false after exactly N advances succeeds | condition still true after N advances raises limit |
| State typing | body returns the declared state signature | missing or wrong-typed loop-carried value |
| Errors | selected region error propagates | backend converts an error into a successful partial result |
| Resource policy | reference and independent backend agree at the boundary | off-by-one charge or silent truncation |

Before a conformance fixture is considered complete, its expected result must be specified independently of the implementation under test. The same fixtures must run against at least two independently implemented executors; two wrappers around the same execution engine do not count as independent implementations.

## 9. Open decisions

- Exact Core encoding for region declarations, references, and semantic versioning.
- Whether region result names are semantically significant or only positional.
- Whether nested bounded loops are allowed in the first slice and how their aggregate resource cost is calculated.
- Whether loop bounds are compile-time constants only or may be input values constrained by a host policy.
- Whether to add explicit `break` and `continue` edges or keep loop exits condition-driven in the first slice.
- How typed errors, cancellation, cleanup, and partial completion cross region boundaries.
- How effect tokens, capability scope, ordering, and revocation interact with branches and loops.
- How functions call regions, whether recursion is supported, and what termination/resource rules apply.
- Whether structured regions remain the public Core representation or lower to a canonical CFG form.

No compiler framework or memory model is selected by this RFC.

## 10. Acceptance gates

1. Review and resolve the open semantic decisions, or record each as an explicit deferral with rationale.
2. Specify types, scope, evaluation order, errors, cancellation, and budget accounting in normative language.
3. Add positive, negative, and boundary fixtures from the matrix, including both branch choices, lazy execution, mismatched yields, out-of-scope references, zero advances, exact-bound termination, and exhausted bounds.
4. Preserve v0.1 behavior and document a tested migration path for the experimental fold.
5. Demonstrate matching results and failure behavior in two independent implementations using the same fixtures.
6. Update the support matrix, threat model, roadmap, and bilingual README only after the implementation and evidence exist.
7. Obtain independent review before marking the design accepted or freezing the semantics.

## ملخص عربي

هذه الوثيقة **مسودة تصميم فقط** وليست ميزة منفذة أو قرارًا معماريًا معتمدًا. تقترح استخدام مناطق ذات مدخلات ومخرجات محددة الأنواع، وتنفيذ فرع واحد فقط من الشرط، وحلقات محدودة تفحص الشرط قبل تنفيذ الجسم وتحمل الحالة صراحةً بين التكرارات.

تحدد المسودة أيضًا نطاق القيم، ومنع الالتقاط الضمني لقيم المناطق الخارجية، والتحقق من الفرعين حتى لو لم يُنفذ أحدهما، ومعنى حد التكرار صفر وحد التكرار المستنفد. والأهم أنها تُبقي دلالة `core.loop.fold` التجريبية في v0.1 كما هي؛ فلا يجوز تغييرها ضمنيًا لتطابق الحلقة الجديدة المقترحة.

يوجد الآن امتداد تجريبي أضيق في v0.1 باسم `core.region.if`، لكنه لا يعني أن فروع Core v1 العامة أو حلقاته أصبحت مدعومة. تظل ميزات Core v1 المقترحة غير معتمدة حتى تُنفذ وتُختبر على منفذين مستقلين وتُراجع المواصفة. تبقى دلالات الذاكرة والملكية والتأثيرات والأخطاء والإلغاء وبعض تفاصيل التمثيل مؤجلة إلى أن تتوفر أدلة ومراجعة كافية.
