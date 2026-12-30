# S1-4 Matrix Contract (specification slice)

**Status:** PARTIAL runtime slice. `core.f64m.transpose` and `core.f64m.matmul` are implemented in the Python interpreter and compiled Python backend; Browser supports both operations; WASM remains unsupported for full S1-4 matrix coverage: it supports only a bounded row-major transpose ABI (`f64[]` input → `core.f64m.transpose` → `f64[]` output). WASM matrix multiplication remains unsupported and fails closed.
**Decision basis:** NOVA-ADR-0016 (C3, ACCEPTED-EXPERIMENTAL) and NOVA-ADR-0028 (transcendental functions outside the core, ACCEPTED-EXPERIMENTAL).
**Scope:** a bounded, deterministic rank-2 matrix representation over existing `f64[]` values, plus the reproducibility policy for future transcendental library operations.

## 1. Current baseline and non-claims

- NOVA currently has finite-only `f64` and `f64[]` values and deterministic scalar/array operations.
- X-3 defines a draft row-major rank-2 tensor representation, but does not register matrix operations.
- The implementation adds no first-class matrix value type or parser syntax; matrices remain explicit shapes over `f64[]`.
- A flat `f64[]` is not a first-class matrix: shape must be carried explicitly and checked at every operation boundary.

## 2. Matrix value model

A matrix is a pair `(rows, columns, data)` where `data` is a flat row-major `f64[]`.

1. `rows` and `columns` are positive i32 dimensions.
2. `len(data) == rows * columns` must hold exactly; mismatch is an error.
3. Element `(r,c)` is `data[r * columns + c]`, with zero-based indices.
4. No implicit reshape, broadcasting, transposition, padding, truncation, or dtype conversion is permitted.
5. Every element and every observable result must be finite binary64.
6. Matrix values are immutable. Operations return new values and never mutate inputs.
7. The total cell count is bounded by the host's declared array/cell limit. Multiplication work must have a separate explicit bound; implementations must fail closed before starting work that exceeds it.

## 3. Implemented pure operations (version 1)

| Operation | Inputs | Result | Preconditions |
|---|---|---|---|
| `core.f64m.transpose` | `matrix:f64[]`, `rows:i32`, `columns:i32` | `f64[]` | Positive dimensions; exact input cell count |
| `core.f64m.matmul` | `left:f64[]`, `right:f64[]`, `rows:i32`, `inner:i32`, `columns:i32` | `f64[]` | Left has rows×inner cells; right has inner×columns cells; output/work limits pass |

The names and signatures below are registered as version 1. Matrix multiplication is defined mathematically by row-major indexing:
`out[r,c] = sum(left[r,k] * right[k,c] for k in 0..inner)`.
Each product is rounded to binary64, then each output cell is accumulated as an exact integer count of 2^-1074 units and rounded once to binary64. Python uses an integer superaccumulator; the browser uses BigInt units. Non-finite products or final sums fail closed. This avoids intermediate-sum overflow and gives the Python and browser paths the same exact accumulation contract. The browser verifier implements both operations. WASM currently lowers only transpose through its bounded array ABI; matrix multiplication remains unsupported and must be rejected.

## 4. Determinism and numerical safety

- Matrix operations are pure and have no ambient effects.
- Each scalar product is rounded to binary64; the exact sum of those rounded products is accumulated in integer 2^-1074 units and rounded once to binary64.
- Any non-finite intermediate or output fails closed; NaN/Infinity are never returned as matrix elements.
- Shape arithmetic is checked before allocation or iteration. Output cell count is bounded by `Limits.max_array_length` (default 1,000,000).
- A backend that lacks the operation reports Unsupported; it must not emulate it with an undocumented semantic change.
- `core.f64m.transpose` work is `rows × columns`; `core.f64m.matmul` work is `rows × inner × columns`. Both are bounded by `Limits.max_matrix_work` (default 20,000,000) before iteration; the `rows × inner × columns` product is checked with overflow-safe integer arithmetic before any iteration or allocation.
- `tools/matrix_reference_oracle.py` is a stdlib-only independent exact-rational oracle. `tests/test_matrix_oracle.py` compares golden vectors and 80 generated matrices against both Python execution paths. WASM transpose has a focused rectangular parity regression; exact-head CI and broader cross-backend conformance remain outstanding.

- **Experimental WASM array ABI v1 (transpose only):** the host plans separate, non-overlapping input/output spans in 64-KiB-page linear memory, reserves the first 16 bytes as a null guard, and aligns each `f64[]` span to 8 bytes. The module exports memory and accepts each array as an `(i32 pointer, i32 element_count)` pair. The host copies finite IEEE-754 binary64 values in little-endian order; the transpose writes into the planned output span and returns its pointer/length through exported globals. Each instance is bounded by the 64-MiB wasm32 memory ceiling, and array-enabled jobs in one batch share a 64-MiB aggregate planned-memory budget. The default array capacity is 1,000,000 elements; dimensions must be positive and match the exact input length, and `rows × columns` must fit `Limits.max_matrix_work`. The current ABI accepts exactly one array input, one transpose node, and one array output. `core.f64m.matmul`, scalar `f64`, multiple array inputs/outputs, and other array operations remain unsupported. The Node response uses a typed `{type:"f64[]", length, data}` payload; the host validates canonical base64, byte count, finite values, and declared length.
## 5. Transcendental library policy (ADR-0028)

`exp`, `log`, `sin`, and related functions remain outside the Core operation set. If introduced, each belongs to a versioned library operation with a named algorithm, documented accuracy and rounding behavior, finite-domain rules, and an independent numerical oracle. Platform `libm` behavior alone is not a portable NOVA contract. No transcendental operation is introduced by this specification.

## 6. Remaining implementation and conformance gaps

- WASM matrix multiplication and broader array-ABI support; transpose has a bounded experimental lowering with parity tests, but exact-head CI and full cross-backend conformance remain required.
- Whether rank-2 matrices remain a view over `f64[]` or become a distinct value type in a later Core version.

## 7. العربية

**الحالة:** تنفيذ جزئي؛ يدعم WASM فقط مسار نقل محدودًا فوق `f64[]` بذاكرة wasm32 مخططة ومحدوديات للعمل والذاكرة؛ أما ضرب المصفوفات فيظل غير مدعوم. يدعم المفسّر وواجهة Python المترجمة والمتصفح العمليتين.

تُمثَّل المصفوفة بزوج الأبعاد `rows` و`columns` ومصفوفة مسطحة `f64[]` بترتيب الصفوف. يجب أن يكون البعدان موجبين، وأن يساوي عدد العناصر حاصل ضربهما تمامًا. يُحسب موضع العنصر `(r,c)` بالصيغة `r * columns + c`. لا يوجد تحويل ضمني للأبعاد أو بثّ أو اقتطاع أو حشو أو تعديل للمدخلات. كل القيم والنتائج المرئية يجب أن تكون أعدادًا ثنائية منتهية.

تُنفذ عمليتا النقل والضرب بالأسماء والتواقيع المحددة أعلاه. يظل التمثيل مصفوفة `f64[]` مسطحة مع أبعاد صريحة. تُقرب كل عملية ضرب إلى f64 ثم تُجمع حدود كل خلية بوحدات صحيحة من 2^-1074 مع تقريب نهائي واحد. يفشل التنفيذ عند اختلاف الأبعاد أو تجاوز حد الخلايا أو العمل أو ظهور قيمة وسيطة غير منتهية. ينفذ المتصفح العمليتين؛ وينفذ WASM النقل فقط ضمن ABI محدود، ويجب أن يرفض ضرب المصفوفات وأي مسار مصفوفي آخر غير مدعوم بدل تغيير معناه.

وفق ADR-0028 تبقى الدوال `exp` و`log` و`sin` خارج مجموعة عمليات Core. وإذا أضيفت لاحقًا، فتكون ضمن مكتبة ذات إصدار وخوارزمية مسماة وحدود دقة وتقريب موثقة ومرجع عددي مستقل؛ ولا يكفي الاعتماد على اختلافات `libm` بين المنصات.

**المتبقي قبل إكمال S1-4:** تنفيذ WASM لضرب المصفوفات وتوسيع ABI المصفوفات، واجتياز اختبارات CI والتوافق العابر للواجهات، والبت لاحقًا في الحاجة إلى نوع مصفوفة مستقل.
