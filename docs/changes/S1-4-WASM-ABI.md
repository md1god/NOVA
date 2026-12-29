# S1-4 — WASM matrix ABI proposal

## Work done
- Added docs/design/wasm-f64-array-abi.md to specify a bounded wasm32 pointer/length representation for f64[] and row-major matrices.
- Recorded the required fixed-memory ownership model, checked allocation arithmetic and per-invocation lifetime.
- Specified why the current exact 2^-1074-unit matrix sum cannot be replaced by naive f64 accumulation.
- Derived a bounded fixed-limb accumulator requirement for the configured one-million-element maximum and listed numerical acceptance vectors and implementation gates.
- Preserved the current fail-closed behavior and existing WASM regression tests.

## Limits
This is a design checkpoint, not implementation. The WASM backend still rejects f64/f64[] and matrix transpose/matmul. S1-4 remains IN_PROGRESS until array memory, exact accumulation, matrix lowering and differential conformance all pass.

## العربية
أُضيف مقترح ABI محدود لمصفوفات f64 في WASM يحدد زوج المؤشر/الطول، وحدود الذاكرة، وعمر البيانات، وآلية تراكم صحيح تحافظ على الجمع الدقيق الحالي. هذا عمل تصميمي فقط؛ لم يُنفذ دعم المصفوفات بعد، ويستمر WASM في الرفض الصريح حتى نجاح اختبارات الذاكرة والتوافق العددي.

STATUS: partial
