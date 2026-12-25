# S1-4 Matrix Contract (specification slice)

**Status:** PROPOSED, spec-first only. No matrix runtime type or operation is implemented by this document.
**Decision basis:** NOVA-ADR-0016 (C3, ACCEPTED-EXPERIMENTAL) and NOVA-ADR-0028 (transcendental functions outside the core, ACCEPTED-EXPERIMENTAL).
**Scope:** a bounded, deterministic rank-2 matrix representation over existing `f64[]` values, plus the reproducibility policy for future transcendental library operations.

## 1. Current baseline and non-claims

- NOVA currently has finite-only `f64` and `f64[]` values and deterministic scalar/array operations.
- X-3 defines a draft row-major rank-2 tensor representation, but does not register matrix operations.
- This document adds no type, opcode, parser syntax, runtime behavior, or backend support.
- A flat `f64[]` is not a first-class matrix: shape must be carried explicitly and checked at every operation boundary.

## 2. Proposed matrix value model

A matrix is a pair `(rows, columns, data)` where `data` is a flat row-major `f64[]`.

1. `rows` and `columns` are positive i32 dimensions.
2. `len(data) == rows * columns` must hold exactly; mismatch is an error.
3. Element `(r,c)` is `data[r * columns + c]`, with zero-based indices.
4. No implicit reshape, broadcasting, transposition, padding, truncation, or dtype conversion is permitted.
5. Every element and every observable result must be finite binary64.
6. Matrix values are immutable. Operations return new values and never mutate inputs.
7. The total cell count is bounded by the host's declared array/cell limit. Multiplication work must have a separate explicit bound; implementations must fail closed before starting work that exceeds it.

## 3. Candidate pure operations (names are provisional)

| Candidate | Inputs | Result | Preconditions |
|---|---|---|---|
| `core.f64m.transpose` | `matrix:f64[]`, `rows:i32`, `columns:i32` | `f64[]` | Positive dimensions; exact input cell count |
| `core.f64m.matmul` | `left:f64[]`, `right:f64[]`, `rows:i32`, `inner:i32`, `columns:i32` | `f64[]` | Left has rows×inner cells; right has inner×columns cells; output/work limits pass |

These names and signatures are proposals, not registered operations. Matrix multiplication is defined mathematically by row-major indexing:
`out[r,c] = sum(left[r,k] * right[k,c] for k in 0..inner)`.
The accumulation rule, rounding contract, overflow behavior, and exact resource accounting must be frozen before implementation. No backend may silently substitute a different reduction order while claiming bitwise parity.

## 4. Determinism and numerical safety

- Matrix operations are pure and have no ambient effects.
- The implementation must state whether accumulation is correctly rounded, reproducible within a specified tolerance, or bitwise identical. That classification is part of the operation passport.
- Any non-finite intermediate or output fails closed; NaN/Infinity are never returned as matrix elements.
- Shape arithmetic must be checked before allocation or iteration, including overflow-safe calculation of rows×columns and rows×inner×columns.
- A backend that lacks the operation reports Unsupported; it must not emulate it with an undocumented semantic change.
- Tests must include rectangular matrices, identity/zero cases, dimension mismatches, zero/negative dimensions, cell/work limit boundaries, overflow, and deterministic repeated execution.
- An independent reference must use a separately written algorithm and cover golden vectors as well as generated small matrices.

## 5. Transcendental library policy (ADR-0028)

`exp`, `log`, `sin`, and related functions remain outside the Core operation set. If introduced, each belongs to a versioned library operation with a named algorithm, documented accuracy and rounding behavior, finite-domain rules, and an independent numerical oracle. Platform `libm` behavior alone is not a portable NOVA contract. No transcendental operation is introduced by this specification.

## 6. Open decisions before runtime implementation

- Final operation names, signatures, and semantic versions.
- Correctly-rounded versus tolerance-based matrix accumulation, and the exact summation algorithm.
- Default matrix cell and multiplication-work limits, including their relationship to host limits.
- Whether rank-2 matrices remain a view over `f64[]` or become a distinct value type in a later Core version.
- Required backend support and conformance rollout order.

## 7. العربية

**الحالة:** مسودة مواصفة فقط؛ لا تضيف نوع مصفوفة أو عمليات تنفيذية إلى NOVA.

تُمثَّل المصفوفة المقترحة بزوج الأبعاد `rows` و`columns` ومصفوفة مسطحة `f64[]` بترتيب الصفوف. يجب أن يكون البعدان موجبين، وأن يساوي عدد العناصر حاصل ضربهما تمامًا. يُحسب موضع العنصر `(r,c)` بالصيغة `r * columns + c`. لا يوجد تحويل ضمني للأبعاد أو بثّ أو اقتطاع أو حشو أو تعديل للمدخلات. كل القيم والنتائج المرئية يجب أن تكون أعدادًا ثنائية منتهية.

تُقترح عمليتا النقل والضرب بأسماء وتواقيع مؤقتة فقط. يتطلب ضرب المصفوفات تطابق البعدين الداخليين، والتحقق من حدود الخلايا والعمل قبل بدء التنفيذ، وتحديد قاعدة جمع وتقريب قابلة للاختبار. يجب أن يفشل التنفيذ بوضوح عند اختلاف الأبعاد أو تجاوز الحدود أو ظهور قيمة غير منتهية. وعلى أي منفّذ لا يدعم العملية أن يعلن عدم الدعم بدل تغيير معناها بصمت.

وفق ADR-0028 تبقى الدوال `exp` و`log` و`sin` خارج مجموعة عمليات Core. وإذا أضيفت لاحقًا، فتكون ضمن مكتبة ذات إصدار وخوارزمية مسماة وحدود دقة وتقريب موثقة ومرجع عددي مستقل؛ ولا يكفي الاعتماد على اختلافات `libm` بين المنصات.

**القرارات المفتوحة قبل التنفيذ:** أسماء العمليات وإصداراتها النهائية، خوارزمية الجمع ودقة النتائج، حدود الخلايا والعمل، وهل تظل المصفوفة تمثيلًا فوق `f64[]` أم تصبح نوعًا مستقلًا، وترتيب دعم المنفّذات. هذه المسودة لا تدّعي تنفيذ أي من ذلك.
