# Support matrix · مصفوفة الدعم

What each executor accepts today (checked against the code; update with every change). See the detailed [type and operation coverage](TYPE-OPERATION-MATRIX.md). The machine-readable snapshot is [FEATURE-STATUS.json](FEATURE-STATUS.json).
**Rule:** a receipt the browser verifier cannot fully re-execute is reported `unsupported`, never `verified`.

| Feature · الميزة | Validator | Interpreter | Python backend | Browser verifier (`web/`) | WASM backend (Node, subset) |
|---|---|---|---|---|---|
| `i32` / `bool` ops, checked and wrapping | yes | yes | yes | yes | yes |
| Runtime inputs (`i32`, `i64`, `bool`, `f64`, `f64[]`) | yes | yes | yes | yes (basic `f64[]` subset; max 1,000,000 elements) | yes (bool/i32/i64 only) |
| `i64` inputs, constants, checked arithmetic, comparisons, and explicit casts | yes | yes | yes | yes | yes |
| Scalar `f64` inputs, constants, arithmetic, comparison, negation, absolute value, square root, and `i32.to_f64` | yes | yes | yes | yes | **unsupported** |
| `f64[]` types, inputs, and array operations | yes | yes | yes | partial (`len`, `get`, `sum`, `mean`, `min`, `max` only; exactly ±2^53 integer inputs are supported, values outside that boundary are unsupported) | **unsupported** |
| Track S numerics (statistics, seeded permutation/bootstrap, p-adjust) | yes | yes | yes | **unsupported** | **unsupported** |
| `require` / `ensure` contracts | yes | yes | yes | yes | yes |
| Bounded scalar loop fold (`core.loop.fold`) | yes | yes | yes | yes (5,000,000 body-node replay cap) | yes (`max_iters` must be 1–1,000,000,000; exceeded limit is an error) |
| `core.bool.assert` | yes | yes | yes | **unsupported** | **unsupported** |
| Capabilities and effects (`core.i32.trace`) | yes | yes (fail-closed, re-checked per effect) | yes | **unsupported** | **unsupported** |
| Receipts: make and verify | n/a | yes | yes | verify only, for the supported subset | no |
| Formal proof artifacts / independent proof checker | proposal only | not implemented | not implemented | not implemented | not implemented |

**Extreme-scale mean.** The browser verifier mirrors Python's exact-ratio fallback when `math.fsum` partial accumulation for `f64[] mean` overflows. It sums exact BigInt units of `2^-1074` and rounds the final ratio once; `f64[] sum` remains fail-closed near magnitude overflow and may be reported as `unsupported` rather than guessed.

**Receipt schema.** `verify_receipt` (Python) accepts only the top-level fields `format`, `graph`, `module`, `inputs`, `result`, `digests`, `backends`, and (for format `nova.receipt/0.2`) `contracts`. Both formats require `backends` to be exactly `["interpreter", "python"]` in that order. Any other top-level field is rejected with one `Unknown receipt field 'x'.` message per unknown field, sorted. A 0.1 receipt cannot carry `contracts`. The backend declaration is metadata validation, not a signature or proof of who created the receipt.

**Formal proof boundary.** The proof-artifact RFC and its candidate JSON envelope schema are design-only. The schema checks data shape, not theorem validity. No NOVA executor currently checks machine-readable theorem proofs, and no compiler backend is formally proved to preserve Core semantics. `require`/`ensure` are runtime checks for the specific execution; a receipt is reproducibility evidence only. See [Proof artifacts and verification claims](PROOF-ARTIFACTS-001.md).

**Receipt verification differs.** The Python `verify_receipt` returns a `list[str]` of problems (an empty list means the receipt reproduces) and re-executes the receipt on the interpreter and Python backend. The browser verifier returns `{status, problems, contracts}` and re-executes only with its own JavaScript interpreter; unknown top-level fields are reported as `Unknown receipt field 'x'.` problems by Python and as `unsupported` by the browser, and unknown module/graph/node fields surface as `NovaError` problems in Python and as `unsupported` in the browser.

**WASM backend.** `src/nova/wasm.py` (experimental, `partial`) supports only `bool`, `i32` and `i64` graphs, contracts and `core.loop.fold`; anything else raises "unsupported by the wasm backend" at compile time, and the conformance runner reports such cases as skipped, not passed. It needs `node` to run code, is not a sandbox, and its hand-written encoder is part of the trusted base.

**Loop boundary.** `core.loop.fold` is a partial experimental extension supported by the validator, reference interpreter, and Python backend; its `max_iters` must be an integer from 1 through 1,000,000,000, and reaching that limit while the loop still continues is an error, never silent truncation. The NOVA Text parser rejects decimal `max_iters` tokens longer than the supported limit's digit count before calling `int()`. The browser verifier supports loop replay up to 5,000,000 body-node evaluations, after which it reports `unsupported`. Loop bodies may contain only scalar `bool`, `i32`, `i64`, and `f64` results, with no arrays, capabilities, contracts, or nested loops. The body must output `continue` and may output `next_<state>` only for state variables it changes; omitted next-state outputs carry their current values forward unchanged. This keeps unchanged state concise without making state implicit or permitting undeclared variables. Each loop body iteration is limited by the remaining cell budget: the body execution receives `Budget(max_cells=budget.max_cells - cells)`, and body results do not accumulate across iterations.

**Type caveat.** The validator accepts a few additional constant-only types (`u32`, `u64`, `f32`; `i64` is a general type in the Python executors and browser verifier) that are not general input or operation types. In particular, the `f32` constant path does not yet establish binary32 rounding semantics. See [TYPE-OPERATION-MATRIX.md](TYPE-OPERATION-MATRIX.md).

**Limits vs budgets.** `Limits` bound the cost of *validating* hostile input (nodes, identifiers, array length,
permutations, permutation work). `Budget` (steps, estimated work units, result cells) bounds *execution* in the reference interpreter only (`--max-steps`, `--max-work`, `--max-cells`); the Python backend and browser verifier do not enforce it, with memory counted abstractly in cells, not bytes. Loop body iterations are limited by the remaining cells and body results do not accumulate across iterations.

<div dir="rtl" lang="ar">

يبيّن الجدول ما يقبله كل منفّذ اليوم. راجع [مصفوفة الأنواع والعمليات التفصيلية](TYPE-OPERATION-MATRIX.md). **القاعدة:** أي إيصال لا يستطيع متحقق المتصفح إعادة تنفيذه كاملًا يُعرض «غير مدعوم» وليس «متحقَّق» أبدًا. و`Limits` تقيّد كلفة **التحقق** من مدخلات عدائية، أما ميزانية التنفيذ الاختيارية (عدد الخطوات وتقدير وحدات العمل وخلايا النتائج) فموجودة للمفسّر المرجعي فقط (`--max-steps` و`--max-work` و`--max-cells`؛ وكل تكرار لجسم الحلقة محدود بالخلايا المتبقية ولا تتراكم نتائج الجسم عبر التكرارات)؛ ويفرض متحقق المتصفح سقفاً مستقلاً لإعادة تشغيل الحلقات قدره 5 ملايين تقييم لعقد جسم الحلقة. ليست هذه حدوداً للوقت الفعلي أو استهلاك المعالج أو الذاكرة؛ وميزانية الذاكرة والعزل المفروض من نظام التشغيل ما زالا غير متاحين.

**حدود الحلقات:** يدعم المدقق والمفسر المرجعي وPython backend الامتداد التجريبي الجزئي `core.loop.fold`. يجب أن تكون `max_iters` عددًا صحيحًا من 1 إلى 1,000,000,000؛ وإذا بلغته الحلقة وما زالت مستمرة فهذا خطأ وليس قطعًا صامتًا للتنفيذ. يرفض محلّل NOVA Text رموز `max_iters` العشرية التي تتجاوز عدد أرقام الحد المدعوم قبل استدعاء `int()`. ويدعم متحقق المتصفح إعادة تشغيل الحلقات حتى 5 ملايين تقييم لعقد جسم الحلقة، ثم يرفض الحلقات الأطول بوصفها غير مدعومة. يقتصر جسم الحلقة على نتائج مفردة من `bool` و`i32` و`i64` و`f64`، ولا يسمح بالمصفوفات أو الصلاحيات أو العقود أو الحلقات المتداخلة. يجب إخراج `continue`، ويمكن إخراج `next_<state>` للمتغيرات التي تغيرت فقط؛ أما الحالة التي لا يظهر لها مخرج جديد فتحتفظ بقيمتها الحالية. هذا يقلل الكتابة دون جعل الحالة أو المتغيرات ضمنية. وكل تكرار لجسم الحلقة محدود بالخلايا المتبقية ولا تتراكم نتائج الجسم عبر التكرارات.

**تغطية الأعداد العائمة والمصفوفات في المتصفح:** يدعم المتحقق العمليات العددية على `f64` المفردة، والعمليات الأساسية على `f64[]`: `len` و`get` و`sum` و`mean` و`min` و`max`، بحد أقصى مليون عنصر. ويطابق `mean` الحساب النسبي الدقيق الاحتياطي في Python عندما يفيض تجميع `math.fsum` الوسيط؛ إذ يجمع وحدات BigInt الدقيقة `2^-1074` ويقرّب النسبة النهائية مرة واحدة. أما `sum` فيظل مغلقًا بأمان قرب فيض مجموع المقادير وقد يُعرض «غير مدعوم» بدل التخمين. تظل بقية عمليات المصفوفات والعمليات الإحصائية غير مدعومة؛ ويقبل ±2^53 بدقة في مواضع `f64`، لكنه يعرض الأعداد الصحيحة خارج هذا النطاق بوصفها «غير مدعومة» بدل تقريبها.

**حدود الإثبات الرسمي:** مسودة شهادات الإثبات تصميم فقط. لا يوجد حاليًا منفّذ في NOVA يتحقق من براهين آلية، ولا يوجد backend ثبت رسميًا أنه يحافظ على دلالات Core. تظل `require` و`ensure` فحوصًا وقت التشغيل للمدخلات المنفذة، والإيصال دليلًا على قابلية إعادة التنفيذ فقط. راجع [مسودة شهادات الإثبات](PROOF-ARTIFACTS-001.md).

**مخطط الإيصال وإعلان المنفّذات:** يشترط التنسيقان `nova.receipt/0.1` و`nova.receipt/0.2` وجود الحقل `backends` بالقائمة المرتبة المطابقة تمامًا `["interpreter", "python"]`. ويضيف التنسيق `0.2` حقل `contracts`، بينما لا يسمح التنسيق `0.1` به. يتحقق Python من الإيصال بإعادة تشغيل المفسّر ومنفّذ Python، أما المتصفح فيعيد التشغيل داخل JavaScript فقط ويتحقق من صحة الإعلان؛ ولا يعد ذلك توقيعًا أو إثباتًا لهوية منشئ الإيصال.

</div>
