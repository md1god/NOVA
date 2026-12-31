# Core tensor and stream operations (X-3)

Implements section 4 of `docs/spec/typed-stream-tensor-contract.md`. The contract leaves two encodings to the implementation; these are the choices.

- `tensor` is a run-time-only Core type: immutable row-major f64 cells plus a shape of rank 1-4. Only `core.tensor.f64.reshape` produces it. It cannot be a graph input, constant or output; use `flatten` or `shape`.
- Shapes and indices are `f64[]` values holding whole numbers. A fraction, a negative value, a wrong rank or a product that differs from the data length fails closed.
- `core.stream.f64.window.mean` and `.sum` return `f64[]`. Window work (windows x length) is capped at 20,000,000 and counted against `Budget.max_work`.
- Provenance stays in the descriptor layer (`nova.tensor`). Core inputs are plain `f64[]`, so a run adds no provenance claim.
- The reference interpreter and compiled Python implement the operations. WASM, native and the browser verifier reject them.

## العربية

`tensor` نوع موجود أثناء التنفيذ فقط وتنتجه `reshape` وحدها، ولا يكون مدخلًا أو ثابتًا أو مخرجًا. الأبعاد والفهارس أعداد صحيحة داخل `f64[]`. العمليات على المفسّر وPython فقط، وبقية المنافذ ترفضها. بيانات المصدر تبقى في طبقة الواصف.
