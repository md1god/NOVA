# Refinement value types — bounded integer interval slice

**Status:** implemented for i32, i64 and u64 in NOVA Text, the Core validator and the reference interpreter; other executors reject refined modules.  
**Motivation:** a named type such as Month = u8 where 1 <= value <= 12 can make a local invariant explicit and checkable. This is inspired by refinement-type ideas; the implementation below does not copy a general predicate language.

## 1. Deliberately restricted predicate model

The first slice supports only inclusive integer intervals over u8, i32, i64 and u64. A refinement is the immutable tuple:

- an ASCII type name beginning with an uppercase letter;
- one integer base type (u8, i32, i64 or u64);
- a constant inclusive minimum and maximum that fit the base type.

There is no user-supplied expression, lambda, plugin, callback or eval. A check performs a fixed number of type/range comparisons, so it terminates and has constant work. Boolean values are not accepted as integers even though Python's bool is an int subclass.

Example:

    month = RefinementType("Month", "u8", 1, 12)
    result = try_construct(month, 6)
    assert result.ok

## 2. Implemented API

- RefinementType validates the type name, supported base type and range at declaration time.
- check_value performs a throwing boundary check and returns an immutable RefinedValue. RefinedValue also validates its own range in `__post_init__`, so direct construction cannot bypass the invariant.
- try_construct returns RefinementResult; a failed value check is stored as a typed NovaError with C6 code/category and a structured payload.
- RefinementRegistry rejects duplicate names and returns names in deterministic sorted order.

A successful check establishes only that this particular value is within the declared interval. It is not a proof about all values, the whole program, or a scientific claim.

## 3. Core integration and its limits

- Text: `input month: i32 in 1..12 as Month` and `m: i32 = const 5 in 1..12 as Month`. They lower to the node attribute `{"refinement": {"name", "min", "max"}}` on `core.input` / `core.const`.
- A name is one type per module: the same name with a different base or bounds is rejected.
- The validator rejects a constant outside its range. The interpreter checks refined inputs at ingress, including loop-body and region inputs, and raises `nova.validation.invalid_input`.
- The checked constructor that returns a result is `refinement.try_construct` (host API).
- Python, WASM and native compilers raise an explicit unsupported error, and the JavaScript verifier fails closed. No executor erases a predicate.
- Core has no u8 type, so u8 refinements exist only in the host API; a Core `Month` uses i32.
- Operation results are not refined: a predicate applies to the declared input or constant only.

A passing check is evidence for that value only, never a proof for all programs.

## 4. العربية

الأنواع المقيدة مدعومة على i32 وi64 وu64 في NOVA Text والمدقق والمفسر المرجعي. الاسم الواحد يعني نوعًا واحدًا داخل الوحدة، والثابت المخالف يرفضه المدقق، والمدخل المخالف يعطي خطأ منظمًا عند الدخول، وبقية المنافذ ترفض صراحة. نوع u8 متاح في واجهة المضيف فقط. نجاح الفحص دليل على تلك القيمة وحدها وليس برهانًا على كل البرامج.
