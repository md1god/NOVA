# Refined integer types in NOVA Text

```
type Month = i32 between 1 and 12
```

- Declared before the first graph; base `i32` or `i64`; bounds are inclusive.
- Usable for `input`, `const` and operation results.
- A constant outside the bounds is rejected by the parser.
- Inputs and results are lowered to ordinary `require` nodes, so the run stops with
  `precondition failed`. No Core, receipt or verifier change.

Limits: run-time checks, not proofs; text syntax only (JSON graphs have no `type`); not usable inside
loop bodies, which may not declare contracts; no `u8`/`u64`, predicates or refined arrays.

## العربية

نوع صحيح مقيد بمجال شامل للطرفين. الثابت خارج المجال يُرفض قبل التشغيل، والمدخل أو النتيجة خارجه
يوقف التشغيل. هذه فحوص وقت التشغيل وليست براهين.
