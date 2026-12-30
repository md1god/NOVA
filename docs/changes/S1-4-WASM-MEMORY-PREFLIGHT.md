# S1-4 — WASM host-memory preflight primitives

## Implemented (stage 1, not yet wired into wasm.py)
- Added src/nova/wasm_memory.py with explicit little-endian f64[] encode/decode, rejecting host-endian numeric memoryviews at the byte-decoding boundary.
- Added bounded wasm32 pointer/length validation: strict integer types (bool rejected), 8-byte alignment, a reserved 16-byte null guard, element-count cap, span-overflow checks, and actual-memory bounds before dereference. `MemorySpan`, `NamedMemorySpan` and `LinearMemoryPlan` also validate direct construction, including non-overlap and in-memory bounds.
- Added deterministic host-side linear-memory planning for named input/output buffers, with a null guard, non-overlapping aligned spans, page-rounded memory size and a 64-MiB default cap.
- The f64 packer rejects integer inputs outside the exactly representable binary64 integer range `[-2^53, 2^53]` rather than silently rounding them. Planning also caps the combined number of named buffers at 1,024.
- Added tests/test_wasm_memory.py for subnormal/negative-zero bit round-trip, exact integer conversion, invalid/non-finite host values, direct span/plan construction, span errors, page bounds, deterministic allocation, fan-out and budget exhaustion.

## Limits
This is the host ABI safety layer only. It is not integrated into src/nova/wasm.py; WASM continues to reject f64[], core.f64m.transpose and core.f64m.matmul. No WebAssembly memory section, pointer/length function ABI, transpose lowering or exact matrix superaccumulator has been landed. The 64-MiB cap is a host-side design default, not yet a live runtime guarantee.

## Next gates
1. Wire the validated plan into the Node runner and a bounded WASM memory section.
2. Add f64[] identity/pass-through and transpose using host-provided output buffers.
3. Add and independently verify the exact fixed-limb superaccumulator.
4. Add matmul lowering and differential golden/property tests.
5. Only then advertise full S1-4 WASM matrix support.

## العربية
أُضيفت المرحلة الأولى من طبقة أمان ذاكرة WASM على جانب المضيف: ترميز/فك ترميز f64[] بترتيب little-endian، والتحقق من المؤشر والطول والمحاذاة وتجاوز العنوان وحدود الذاكرة قبل القراءة، وتخطيط حتمي لمخازن الإدخال والإخراج دون تداخل وبحد افتراضي 64 MiB. تشمل الاختبارات القيم الجزئية الدقيقة والصفر السالب والمدخلات غير المنتهية ومؤشرات غير صالحة وتجاوز الذاكرة.

هذه الأدوات لم تُربط بعد بمترجم WASM؛ لذلك ما زال f64[] وعمليتا المصفوفات مرفوضة صراحةً. المتبقي هو دمج الذاكرة في Node runner، وتمرير المؤشر/الطول، ثم transpose، وبعده مجمّع matmul الصحيح الدقيق، واختبارات مقارنة مستقلة.

STATUS: partial
