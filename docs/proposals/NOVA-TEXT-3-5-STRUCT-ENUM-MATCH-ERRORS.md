# NOVA Text proposal: struct / enum / match / typed errors (items 3-5)

Status: proposal (no spec change). Scope: parser/lowering only (`src/nova/text.py`) when possible.

## 0. Existing baseline (read first)
- Parser: `src/nova/text.py` line-oriented, lowers to `nova.graph/0.1`.
- Core has no struct/enum/match/error-union types. `core.bool.select` is eager (computes both branches).
- Lazy conditional exists: `core.region.if` with `@then`/`@else` region graph attrs and explicit inputs/condition.
- Validation/execution/receipt remain in existing core.

## 1. `struct` (item 3)
Syntax:
```nova
struct Point {
  x: i32
  y: i32
}
```
Lowering (parse-time desugar, no Core change):
- `struct` declaration registers field names/types/order.
- Construction: `p: Point = Point(x: a, y: b)` lowers to no node; binds alias map `p.x -> a`, `p.y -> b` (or node refs).
- Field access: `v: i32 = p.x` lowers to alias/reference to the bound node output.
- Limits: max fields (e.g. 64), no duplicate field names, no unknown fields, field types must be existing NOVA Text scalar types supported by current lowering.
- Rejection: duplicate struct name, unknown struct/type, missing/extra field, type mismatch.

## 2. `enum` + `match` (item 4)
Syntax:
```nova
enum Color { Red, Green, Blue }

r: i32 = match c {
  Red => 1
  Green => 2
  Blue => 3
}
```
Lowering:
- `enum` declares variants (no payload in v1 slice). Representation is `i32` tag constant (0-based declaration order).
- Enum constructor `Color.Red` lowers to `core.const` i32 tag.
- `match` requires exhaustive coverage of all declared variants; missing/duplicate/unknown arm => parse/lower error before runtime.
- `match` lowers to nested `core.region.if` chain (lazy), **not** `core.bool.select`.
  - For each arm build a tiny region graph returning the arm value.
  - Condition is equality test on tag (`core.i32.eq`).
  - Selected region executes only chosen branch.
- This is required because arms may contain failable operations (div/rem/require/overflowing ops); eager select would execute both arms.

## 3. Typed errors (item 5)
Syntax:
```nova
enum MathErr { DivByZero, Overflow }
fn safe_div(a: i32, b: i32) -> i32 fails MathErr { ... }
```
Lowering/proposal (v1 slice, conservative):
- `fails ErrorEnum` declares possible error domain; error enum variants lower to i32 tags.
- A failing operation inside such fn is represented as explicit result pair `(ok: bool, value: i32, err: i32)` desugared into graph nodes/outputs; no silent default.
- Caller must handle with `match`/`handle` form (proposed):
```nova
v: i32 = safe_div(x, y) handle {
  DivByZero => 0
  Overflow => 0
}
```
  In v1 slice, unhandled call to a failing fn is a lowering error (no implicit propagation except explicit `handle`/`return err`).
- `??` silent default is rejected by parser.
- Because fail paths are explicit, lowering uses `core.region.if` for error/success branches (lazy).

## 4. Safety / semantics rules
- No Core JSON format change; no receipt format change.
- Lowering in parser/desugar only.
- Old programs produce byte-identical graph JSON.
- If lowering cannot prove lazy safety for a match/handle arm, reject explicitly.
- All 4 executors (interpreter, python, wasm where supported, native where supported) must agree or reject explicitly; unsupported constructs must fail closed with clear error.

## 5. Tests required
- Failing-first tests for each item.
- Byte-identical graph for existing programs.
- Match exhaustiveness error before runtime.
- Division-by-zero in unselected match arm does not stop program (lazy region).
- `??` rejected.
- Cross-executor agreement/rejection.
