# NOVA Text Language Reference (v0.1)

**Status:** design/reference for the implemented NOVA Text subset (v0.1).  
**Authority:** this reference describes the behavior implemented by `src/nova/text.py` and validated by `nova.core.validate_module`. The versioned Core Graph semantics remain the execution contract; NOVA Text lowers to Core Graph JSON and adds no second execution model.

> English first, Arabic summary per section. / English أولًا، مع ملخص عربي لكل قسم.

## 1. Purpose / الغرض

NOVA Text is a small, line-oriented, human-readable syntax for authoring NOVA Core Graph modules. It is designed for review, diffs, examples, and debugging. It lowers deterministically to `nova.graph/0.1` JSON.

نص NOVA صياغة صغيرة سطرية لكتابة وحدات NOVA Core Graph. هدفها المراجعة والأمثلة والتصحيح، وتُحوَّل حتميًا إلى JSON بصيغة `nova.graph/0.1`.

## 2. Source file / ملف المصدر

- Source is Unicode text.
- Parser entry point: `nova.text.parse_text(source: str) -> dict`.
- Maximum UTF-8 source size: 64 MiB (`MAX_TEXT_SOURCE_BYTES`).
- Maximum physical source lines: 250000 (`MAX_SOURCE_LINES`).
- Maximum expanded lines after `repeat` unrolling: 250000 (`MAX_EXPANDED_LINES`).
- The parser produces a graph-shaped dict; semantic validation is performed by `validate_module` / `load_module`.

المصدر نص Unicode. يرفض المحلل المصادر غير النصية، أو التي تتجاوز حدود الحجم/الأسطر، أو التي تحتوي على قيم Unicode غير صالحة. المحلل يبني البنية فقط؛ والتحقق الدلالي يتم في `validate_module`.

## 3. Lexical structure / البنية اللفظية

### 3.1 Lines and whitespace
- Source is processed line by line (`splitlines()` semantics).
- Leading/trailing ASCII whitespace around a statement is ignored.
- Empty lines are ignored.
- One statement per line (except block delimiters `{` / `}` which appear on their own statement lines).

### 3.2 Comments
- `#` starts a comment when it appears outside a string literal.
- The comment runs to end of line.
- A `#` inside a string literal does not start a comment.
- An unterminated string is not treated as code+comment; it remains an error.

### 3.3 Identifiers
```ebnf
ident      = letter_or_underscore , { letter_or_digit_or_underscore } ;
qualified  = ident , { "." , ident } ;
type_name  = ident , [ "[]" ] ;          (* e.g. i32, bool, f64, i64, u64, str, bytes, f64[] *)
```
Where `letter_or_underscore` is `[A-Za-z_]` and `letter_or_digit_or_underscore` is `[A-Za-z0-9_]`.

المعرّفات ASCII بسيطة. أسماء الأنواع الحالية هي معرّف اختياريًا متبوع بـ `[]` (مثل `f64[]`).

### 3.4 Literals
Supported constant literals in `const` statements:

| Form | Syntax | Notes |
|---|---|---|
| Integer | `[+-]?(0|[1-9][0-9]*)` | Decimal only. Parsed as Python int; semantic type/range checked later. Integer literal text longer than 40 chars is rejected early. |
| Float | `[+-]?([0-9]+\.[0-9]+|[0-9]+(\.[0-9]+)?[eE][+-]?[0-9]+)` | Must be finite (`math.isfinite`). |
| Boolean | `true` / `false` | |
| String | JSON string literal (`"..."`) | Parsed with JSON string rules; must decode to a string. |
| Array | `[` elements `]` | Flat arrays only; nested arrays rejected. Elements are literals, comma-separated. |

Array/literal limits:
- Max literal nesting depth: 16.
- Max array literal elements: 1000000.
- Nested array literals are rejected (`[[...]]` is not supported).

العدادات العشرية والكسور المنتهية (finite) وtrue/false وسلاسل JSON ومصفوفات مسطحة فقط مدعومة. المصفوفات المتداخلة مرفوضة.

## 4. Grammar (EBNF) / القواعد

The grammar below describes the accepted NOVA Text surface form. Semantic constraints are listed in §6.

```ebnf
module_file   = { stmt_line } ;
stmt_line     = module_stmt | graph_begin | graph_stmt | graph_end ;

module_stmt   = "module" , ident ;

graph_begin   = "graph" , ident , "{" ;
graph_end     = "}" ;

graph_stmt    = input_stmt
              | const_stmt
              | node_stmt
              | out_stmt
              | cap_stmt
              | require_stmt
              | ensure_stmt
              | adjusted_stmt
              | repeat_begin
              | repeat_end ;

input_stmt    = "input" , ident , ":" , type_name ;
const_stmt    = ident , ":" , type_name , "=" , "const" , literal ;
node_stmt     = ident , ":" , type_name , "=" , qualified , "(" , [ args ] , ")" , [ using_clause ] ;
using_clause  = "using" , ident ;
out_stmt      = "out" , ident , "=" , ref ;
cap_stmt      = "capability" , ident , ":" , ident , "." , ident ;
require_stmt  = "require" , ident ;
ensure_stmt   = "ensure" , ident ;
adjusted_stmt = "adjusted_only" ;

repeat_begin  = "repeat" , ident , "in" , integer , ".." , integer , "{" ;
repeat_end    = "}" ;

args          = arg , { "," , arg } ;          (* max 64 args *)
arg           = ident , ":" , ref | attr_arg ;
attr_arg      = "@" , ("body"|"max_iters"|"result"|"then"|"else") , ":" , token ;

ref           = ident , [ "." , ident ] ;      (* node or node.output; omitted output means .value *)
literal       = integer | float | "true" | "false" | string | array ;
```

Notes:
- `module` may appear once before graphs. The parser requires at least one graph.
- `repeat_end` is lexically `}`; it is only valid inside a repeat block during expansion.
- `attr_arg` is meaningful for `core.loop.fold` (`@body`, `@max_iters`, `@result`) and `core.region.if` (`@then`, `@else`).

ملاحظات: القواعد تصف الشكل السطحي. `module` يظهر مرة واحدة قبل الرسوم. `repeat` يتوسع وقت التحليل. سمات `@...` مدعومة لحالات loop/region المحددة.

## 5. Constructs / التركيبات

### 5.1 Module
```nova
module addition_demo
```
- Optional in shape but recommended.
- If present, must appear once, before any graph.
- Lowers to module `module` field.

### 5.2 Graph
```nova
graph main {
  ...
}
```
- Opens a graph block; `}` closes it.
- At least one graph is required.
- Graph name becomes graph `name`.

### 5.3 Input
```nova
input x: i32
```
- Declares a graph input node.
- Lowers to: `{"id": <name>, "op":"core.input", "version":1, "inputs":{}, "outputs":{"value":<type>}, "attributes":{}}`.
- The caller supplies input values at execution time.

### 5.4 Constant
```nova
left: i32 = const 19
name: str = const "hello"
xs: f64[] = const [1.0, 2.0]
```
- Lowers to `core.const` node with `attributes.value`.

### 5.5 Operation node
```nova
sum: i32 = core.i32.add.checked(left: left, right: right)
flag: bool = core.i32.lt(left: a, right: b)
```
- Calls an operation by qualified name.
- `version` is emitted as `1` by the v0.1 text parser.
- Argument value is a reference: `node` means `node.value`; `node.output` selects an explicit output.
- Output type is declared on the left side and emitted as `outputs.value`.

### 5.6 Capability request and using
```nova
capability log: Trace.Write
...
t1: i32 = core.i32.trace(value: sum) using log
```
- `capability NAME: Domain.Access` declares a requested authority in graph `capabilities`.
- It grants nothing by itself; the execution environment decides.
- `using NAME` binds an effectful operation node to a declared capability name.
- Duplicate capability names are parse errors.

### 5.7 Output
```nova
out answer = sum
out flag = lt.value
```
- Exposes a graph output.
- Reference defaults to `.value` when no output field is given.
- Duplicate output names are parse errors.

### 5.8 Contracts (require / ensure)
```nova
require pre
ensure holds
```
- Declare a contract on a bool node reference (node id).
- `require` is checked as a precondition (failure stops execution with precondition error).
- `ensure` is checked after nodes run and before outputs are returned (postcondition failure stops execution).
- Contracts never change a successful result; they only reject it.
- Duplicate require/ensure of the same node id is a parse error.

### 5.9 adjusted_only
```nova
graph main {
  adjusted_only
  ...
}
```
- Marks the graph as adjusted-only (used by stats/experiment flows where raw unadjusted scans are forbidden).
- Duplicate `adjusted_only` is a parse error.

### 5.10 Repeat unrolling macro
```nova
repeat i in 0..3 {
  n{i}: i32 = const {i}
}
```
- Compile-time (parse-time) unrolling macro, not a runtime loop.
- Range is half-open: `a..b` emits for `i = a, a+1, ..., b-1`; empty when `a >= b`.
- Bounds are literal signed integers (up to 7 digits in the syntax).
- Loop variable may be substituted as `{i}`, `{i+1}`, `{i-2}` inside the body.
- Unknown substitution variable is an error.
- Nesting is allowed up to depth 4.
- Shadowing an outer repeat variable is an error.
- A repeat block must close with `}`.
- Expansion is bounded by `MAX_REPEAT_WORK_UNITS` and `MAX_EXPANDED_LINES`.
- Result is ordinary finite graph nodes; normal node/graph limits still apply.

### 5.11 Conditional region attributes
```nova
result: i64 = core.region.if(
  condition: is_positive,
  amount: amount,
  @then: when_positive,
  @else: when_not_positive
)
```
- `@then` and `@else` are stored as node attributes (graph names), not as normal value inputs.
- Duplicate `@then`/`@else` is a parse error.

### 5.12 Loop fold attributes
```nova
result: i64 = core.loop.fold(
  n: start,
  steps: zero,
  @body: step,
  @max_iters: 1000,
  @result: steps
)
```
- `@body` and `@result` are stored as string attributes.
- `@max_iters` is parsed as an integer attribute when it matches integer syntax; oversized decimal text is rejected early.
- Duplicate loop attributes are parse errors.
- Normal arguments (state inputs) remain node inputs.
- Loop state may be scalar (`bool`, `i32`, `i64`, `f64`) or bounded text (`str`, `bytes`), allowing runtime scanning over bytes/strings with an explicit index state while preserving `repeat` as a compile-time macro. The WASM/browser subsets remain scalar-only.

## 6. Semantic boundary / حدود الدلالة

The parser checks surface syntax and local structural well-formedness. It does **not** prove program validity.

Parser checks (syntax-level):
- valid module/graph structure and block closure;
- known statement forms;
- literal syntax/range-shape limits described above;
- duplicate argument/output/capability/contract/attribute cases listed above;
- repeat expansion limits.

Validator/runtime checks (semantic-level, outside parser):
- unknown operations/types/versions;
- type compatibility and node input/output contracts;
- graph input completeness at execution;
- capability grants and effect authorization;
- contract truth values;
- arithmetic/runtime errors (overflow, div-by-zero, etc.);
- operation-specific limits.

المحلل يتحقق من الشكل البنيوي المحلي فقط. صحة الأنواع والعمليات والقدرات والعقود والتنفيذ يتم التحقق منها لاحقًا في طبقة التحقق/التنفيذ.

## 7. Lowering to Core Graph / الخفض إلى Core Graph

NOVA Text lowers to a dict with shape:
```json
{
  "format": "nova.graph/0.1",
  "module": "<optional>",
  "graphs": [
    {
      "name": "...",
      "nodes": [ ... ],
      "outputs": { "name": "node.value" },
      "capabilities": { "log": "Trace.Write" },
      "requires": ["nodeId"],
      "ensures": ["nodeId"],
      "adjusted_only": true
    }
  ]
}
```

Node shape emitted by parser:
```json
{
  "id": "name",
  "op": "core.i32.add.checked",
  "version": 1,
  "inputs": {"left": "a.value"},
  "outputs": {"value": "i32"},
  "attributes": {},
  "capability": "log"
}
```

`capability`, `requires`, `ensures`, and `adjusted_only` are omitted when unused.

## 8. Diagnostics / التشخيصات

Syntax errors are reported as `NovaError` with line context, e.g.:
- `NOVA Text line 2: ...`
- structural errors such as unterminated graph block / missing graph.

Errors include the original source line number when available.

## 9. Current v0.1 status and non-goals / الحالة الحالية وغير الأهداف

Implemented in this subset:
- module + one or more graphs
- graph inputs
- const/input/op/output/capability/using/require/ensure/adjusted_only
- repeat unrolling macro
- loop/region attribute syntax used by existing examples

Not a claim of a full general-purpose language:
- no user-defined functions/syntax beyond graph structure
- no general control-flow syntax beyond existing loop/region operation attributes and repeat unrolling
- no type inference, imports, generics, traits, pattern matching, or package syntax
- no second execution model; text always lowers to Core Graph

هذا مرجع للنسخة الفرعية v0.1 المنفذة حاليًا، وليس إعلانًا عن اكتمال لغة NOVA العامة.

## 10. Examples / أمثلة

### 10.1 Minimal arithmetic
```nova
module addition_demo
graph main {
  left: i32 = const 19
  right: i32 = const 23
  sum: i32 = core.i32.add.checked(left: left, right: right)
  out answer = sum
}
```

### 10.2 Input and capability
```nova
module inputs_demo
graph main {
  input x: i32
  input y: i32
  s: i32 = core.i32.add.checked(left: x, right: y)
  out sum = s
}
```

```nova
module trace_demo
graph main {
  capability log: Trace.Write
  a: i32 = const 19
  b: i32 = const 23
  sum: i32 = core.i32.add.checked(left: a, right: b)
  t1: i32 = core.i32.trace(value: sum) using log
  out answer = t1
}
```

### 10.3 Contract and repeat
See `examples/gauss_sum_identity.nova` and `examples/euler_primes.nova` for real contract/repeat usage.
## 5.1 Functions (inline, non-recursive)

Top-level `fn` declarations (before graphs) are inlined at parse time (no Core/receipt format change).

```nova
fn add2(a: i32, b: i32) -> i32 {
  sum: i32 = core.i32.add.checked(left: a, right: b)
  return sum
}
```

Call form: `r: i32 = add2(a: x, b: y)` (lowers to normal Core nodes).
Limits: non-recursive, bounded params/body/inline depth/expansions; duplicate fn/param or bad return/type/args rejected.

## 5.2 Test blocks (`nova test`)

Source-level test blocks can be appended to a `.nova` file. They are ignored by `parse_text`/graph lowering (graph/receipt fingerprint unchanged).

```nova
test "adds" {
  graph main
  expect result = 5
}
```

Run: `python -m nova.cli test examples/test_blocks.nova` (or `nova test ...`).
Each block names a graph, optional `input name = <literal>`, and one or more `expect name = <literal>` checks. Tests execute through the normal Core path; they do not add runtime ops or change receipts.

Test blocks must appear at module scope and have unique names. Malformed, misplaced, duplicate-name, or unterminated blocks are rejected during ordinary parsing as well as by `nova test`; they are never silently discarded. The source UTF-8, byte-size, and physical-line preflight runs before test-block scanning. File, encoding, parse, and validation errors from `nova test` are reported as `NOVA error` with exit code 2. Each test assertion is evaluated against the named graph through the existing Core execution path.

**بالعربية:** تُرفض كتل الاختبار المشوهة أو غير المكتملة أثناء التحليل العادي وكذلك عبر `nova test`؛ ولا يتم إسقاطها بصمت. وتُعرض أخطاء قراءة الملف والترميز والتحليل والتحقق في أمر `nova test` بصيغة `NOVA error` مع رمز خروج 2. ويُقيَّم كل تأكيد على الرسم المحدد باستخدام مسار تنفيذ Core الحالي.

## 5.3 Structs (parse-time lowering)

Top-level `struct` declarations are lowered at parse time into scalar node references (no Core/receipt format change).

```nova
struct Point {
  x: i32
  y: i32
}
graph main {
  a: i32 = const 2
  b: i32 = const 3
  p: Point = Point(x: a, y: b)
  sum: i32 = core.i32.add.checked(left: p.x, right: p.y)
  out result = sum
}
```

Rules: declared field names and types are mandatory; field types must be supported scalar types (`bool`, `i32`, `i64`, `u64`, `f64`, `str`, or `bytes`); arrays, tensors, and unknown types are rejected. Missing/extra/duplicate fields and unknown field names are rejected. Each constructor field must reference an earlier graph value of exactly the declared type. Field aliases such as `p.x` resolve in node inputs (including inlined function-call arguments), graph outputs, and `require`/`ensure` contracts. Aliases are scoped to one graph; the struct binding name must remain unique among graph values and cannot be reused by a later input or node declaration. Structs create no runtime object and do not change Core or receipt formats.

**بالعربية:** تُلزم البنية أسماء الحقول وأنواعها المعلنة، ويقتصر نوع الحقل على الأنواع القياسية المدعومة (`bool` و`i32` و`i64` و`u64` و`f64` و`str` و`bytes`)؛ وتُرفض المصفوفات والموترات والأنواع غير المعروفة. كما تُرفض الحقول الناقصة أو الزائدة أو المكررة أو غير المعروفة. يجب أن يشير كل حقل عند الإنشاء إلى قيمة سابقة في الرسم البياني من النوع المطابق تمامًا. تعمل مراجع الحقول مثل `p.x` في مدخلات العقد (بما في ذلك معاملات الدوال المضمنة) ومخرجات الرسم وعقود `require` و`ensure`. وتظل الأسماء المستعارة محصورة داخل الرسم الواحد، ويجب أن يظل اسم ربط البنية فريدًا وألا يُعاد استخدامه لتعريف قيمة لاحقة؛ ولا تُنشئ البنية كائنًا وقت التشغيل أو تغيّر صيغة Core أو الإيصالات.


## 5.4 Enum + match (lazy, exhaustive)

Top-level `enum` declares variants (i32 tags). `match` lowers to nested `core.region.if` region graphs (lazy), not `core.bool.select`.

```nova
enum Choice {
  Safe
  Boom
}
graph main {
  pick: i32 = const 0
  x: i32 = const 10
  zero: i32 = const 0
  r: i32 = match pick {
    Safe => x
    Boom => core.i32.div.checked(left: x, right: zero)
  }
  out result = r
}
```

Rules: arms must cover every variant exactly once (non-exhaustive/duplicate/unknown => error). Arm expression may be a literal, node ref, or a single op call; the selected arm executes lazily in a region graph, so an unselected failing arm does not run. No Core/receipt format change.


## 5.5 Typed errors (v1 surface)

`fn` may declare `fails ErrorEnum`. v1 enforces explicit handling discipline at parse/lowering time:

- `??` silent-default operator is rejected.
- a call to a `fails` fn without explicit handling is rejected.
- `fails` enum must exist.
- runtime trap-catching handle lowering is **not yet supported** (unsupported forms rejected with a clear error).

```nova
enum MathErr { DivByZero }
fn safe_div(a: i32, b: i32) -> i32 fails MathErr {
  r: i32 = core.i32.div.checked(left: a, right: b)
  return r
}
```
