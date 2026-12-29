# S1-4 — WASM f64[] / matrix ABI design proposal

**Status:** design proposal only; no WASM f64 or array support is implemented by this document.
**Baseline:** current \`src/nova/wasm.py\` supports scalar bool/i32/i64/u64 and deliberately rejects f64 and f64[]. The matrix contract is in \`docs/spec/matrix-contract.md\`.

## 1. Required semantic contract

The WASM backend must implement the existing operations without changing their meaning:

- \`core.f64m.transpose(matrix, rows, columns)\`
- \`core.f64m.matmul(left, right, rows, inner, columns)\`

The matrix stays a row-major view over a flat f64[]; dimensions remain explicit i32 values. Both operations must share the Python/browser contract:

- positive dimensions and exact input lengths;
- output cell count <= \`Limits.max_array_length\`;
- transpose work = rows × columns;
- matmul work = rows × inner × columns <= \`Limits.max_matrix_work\`;
- check shape arithmetic and bounds before allocation or reading;
- each product is rounded to binary64; each output cell accumulates the exact integer sum of those rounded products in units of 2^-1074, with one final round-to-nearest-even conversion;
- non-finite inputs/products/results fail closed.

## 2. Proposed wasm32 host ABI

Use linear memory with an explicit pointer/length pair for every f64[] value:

- pointer: unsigned wasm32 byte offset, 8-byte aligned;
- length: i32 element count (not byte count);
- payload: little-endian IEEE-754 binary64 elements;
- dimensions: i32 scalar arguments, checked positive before multiplication;
- returned arrays: pointer/length pair, owned by the invocation arena until the host copies the output.

The generated module should export its memory and expose an entry point whose scalar graph inputs remain scalar and whose f64[] inputs expand to (ptr, len). The Node host runner writes JSON arrays into bounded memory before calling the entry point, validates the returned pointer/length pair, copies outputs, and rejects out-of-range regions.

## 3. Allocation and resource model

A fixed, non-growing linear memory is preferred for the first slice. The backend needs an explicit maximum byte budget, aligned bump allocation, checked pointer addition/multiplication and a per-invocation reset. It must reject allocation before touching memory if the request crosses either the byte budget or \`max_array_length\`. No unbounded \`memory.grow\`, host pointer aliasing, or reuse of caller input storage for results.

A first version should keep values immutable. Output buffers are disjoint from input buffers. The host owns the lifetime of all memory for one invocation and copies the final output before discarding the module instance/memory.

## 4. Exact accumulation is the hardest part

A direct f64 accumulator is not equivalent to the current matrix contract: it can overflow on intermediate sums and produces order-dependent rounding. The WASM implementation needs a bounded software superaccumulator.

A sufficient first design is separate positive and negative unsigned limb arrays sized for the worst possible sum: binary64 significands are at most 53 bits, their smallest quantum is 2^-1074, their largest finite value occupies fewer than 2098 such units, and a 1,000,000-term sum needs fewer than 2118 magnitude bits. A fixed 34 × 64-bit accumulator therefore covers the configured maximum cell count with margin. After accumulating, subtract magnitudes and perform one exact round-to-nearest-even conversion to f64. This path needs independent golden vectors for subnormal values, cancellation, carry across limbs, ties-to-even, overflow and underflow.

The WASM target must not silently replace the contract with naive multiply/add, host \`libm\`, SIMD reassociation, or JavaScript floating-point reduction.

## 5. Staged implementation and acceptance gates

1. Add the byte budget and pointer/length validation in the host bridge; test malformed, unaligned, overflowing and out-of-memory spans.
2. Add f64 load/store, finite checks and bit decomposition; test all binary64 boundary classes.
3. Implement and independently test the fixed-limb exact accumulator before wiring matrix ops.
4. Add transpose, then matmul, with shape/work checks before allocation.
5. Differentially compare WASM against the interpreter and exact-rational oracle over golden, generated and adversarial cases.
6. Only then add WASM support to the feature/support matrix and advance S1-4 status.

## 6. Current fail-closed behavior

Until all gates above pass, \`compile_graph\` must continue to reject f64, f64[] and both matrix operations as \`unsupported by the wasm backend\`. Existing regression tests in \`tests/test_wasm.py\` assert this. Rejection is safer than producing a result that differs numerically or overruns linear memory.

## 7. العربية

**الحالة:** مقترح تصميم فقط؛ لا يضيف هذا المستند دعمًا فعليًا لـ f64 أو المصفوفات في WASM.

يقترح هذا التصميم تمثيل كل قيمة \`f64[]\` بزوج (مؤشر، طول) داخل ذاكرة WASM الخطية، مع بيانات binary64 بترتيب little-endian ومحاذاة 8 بايت. تبقى أبعاد المصفوفة صريحة، وتُفحص الأبعاد والأطوال وحدود الذاكرة والعمل قبل أي قراءة أو تخصيص. يجب أن تكون ذاكرة كل استدعاء محدودة وثابتة أولًا، مع تخصيص bump محدود ونتائج منفصلة غير قابلة للتعديل.

أصعب جزء هو الحفاظ على عقد الجمع الدقيق الحالي. الجمع العادي بـ f64 غير مكافئ بسبب overflow والتقريب وترتيب العمليات. لذلك يقترح التصميم مجمعًا صحيحًا ثابتًا من 34 كلمة × 64 بت لكل خلية، ثم تقريبًا نهائيًا واحدًا إلى binary64. يجب اختبار الحالات الجزئية الدقيقة، والإلغاء، وانتقال الحمل، وربط التعادل بطريقة round-to-nearest-even، والفيض قبل دمج العمليتين.

إلى أن تنجح مراحل الذاكرة والمجمع والاختبارات التفاضلية، يجب أن يستمر WASM في رفض f64 وf64[] وعمليات المصفوفة صراحةً بدل إعطاء نتيجة غير مطابقة أو تعريض الذاكرة للتجاوز.

STATUS: partial

## Stage 1 implementation checkpoint (2026-12-29)

`src/nova/wasm_memory.py` now contains host-side helpers for little-endian finite f64[] encoding, wasm32 pointer/length validation, 8-byte alignment, page-bounded memory sizing and deterministic input/output buffer planning. The helpers are unit-tested but are not called by `src/nova/wasm.py` or the Node runner yet. They therefore establish reusable preflight primitives, not a live ABI or array support. The backend must continue rejecting f64[] and matrix operations until the memory section, pointer/length call ABI, output ownership, exact accumulator and differential tests are integrated.
