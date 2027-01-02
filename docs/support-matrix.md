# Support matrix · مصفوفة الدعم

What each executor accepts today (checked against the code; update with every change). See the detailed [type and operation coverage](TYPE-OPERATION-MATRIX.md). The machine-readable snapshot is [FEATURE-STATUS.json](FEATURE-STATUS.json).
**Rule:** a receipt the browser verifier cannot fully re-execute is reported `unsupported`, never `verified`.

| Feature · الميزة | Validator | Interpreter | Python backend | Browser verifier (`web/`) | WASM backend (Node, subset) | Native AOT (C11 subset) |
|---|---|---|---|---|---|---|
| `i32` / `bool` ops, checked and wrapping | yes | yes | yes | yes | yes | partial: checked add/sub/mul/div/rem; wrapping add/sub/mul; i32 comparisons; bool logic/select; conformance 95/146, 51 unsupported skipped, 0 failed ([52561970159](https://github.com/md1god/NOVA/actions/runs/52561970159)) |
| Runtime inputs (`i32`, `i64`, `u64`, `bool`, `f64`, `f64[]`, `str`) | yes | yes | yes | partial (`i32`/`i64`/`u64`/`bool`/`f64` and basic `f64[]` subset; max 1,000,000 elements; `str` unsupported) | partial (bool/i32/i64/u64 only) | partial: positional i32/bool CLI arguments |
| `i64` inputs, constants, checked arithmetic, comparisons, and explicit casts | yes | yes | yes | yes | yes | unsupported |
| `u64` inputs, constants, checked arithmetic, comparisons, and explicit i64↔u64 checked casts | yes | yes | yes | yes | partial (all listed scalar u64 operations; loops/regions retain their separate limits) | unsupported |
| `str` inputs/constants and `core.str.normalize_arabic.arabic_1` (versioned Arabic normalization) | yes | yes | yes | **unsupported** | **unsupported** | unsupported |
| Scalar `f64` inputs, constants, arithmetic, comparison, negation, absolute value, square root, and `i32.to_f64` | yes | yes | yes | yes | **unsupported** | unsupported |
| `f64[]` types, inputs, and array operations | yes | yes | yes | partial (`len`, `get`, `core.f64a.dot`, `sum`, `mean`, `min`, `max`, plus bounded `core.f64m.transpose`/`core.f64m.matmul`; exactly ±2^53 integer inputs are supported, values outside that boundary are unsupported; `Limits.max_matrix_work` bounds matrix-operation work) | partial (one `f64[]` input → bounded row-major `core.f64m.transpose` → one `f64[]` output; host-planned wasm32 memory; finite little-endian f64; positive dimensions and exact shape; `max_array_length`, `max_matrix_work`, and 64-MiB aggregate batch-memory limits; `core.f64m.matmul` and other array operations remain unsupported) | unsupported |
| Track S numerics (statistics, seeded permutation/bootstrap, p-adjust) | yes | yes | yes | partial (deterministic `f64a.rank`/`corr.pearson`/`corr.spearman`/`var.sample`/`std.sample`/`append`, `stats.cohens_d`, `scan.corr.r`/`scan.spearman.r`, `fisher_exact`, `chi_square`, `p_adjust.bonferroni`/`bh`, `confirm.bh`, `split.discovery`/`holdout`; bounded seeded `power.two_proportion`/`mde.two_proportion` with a 5,000,000-unit replay cap; PRNG-dependent permutation/bootstrap/scan remain unsupported) | **unsupported** | unsupported |
| `require` / `ensure` contracts | yes | yes | yes | yes | yes | yes: graph-level bool predicates |
| Contract report and restricted static proof (`nova.contracts`) | n/a | n/a | partial (standalone `bool`/`i32` input-bound abstract interpreter; everything outside the subset is `unproved`) | not implemented | not implemented | not implemented |
| Bounded scalar loop fold (`core.loop.fold`) | yes | yes | yes | yes (5,000,000 body-node replay cap) | yes (`max_iters` must be 1–1,000,000,000; exceeded limit is an error) | unsupported |
| Experimental pure conditional regions (`core.region.if`) | yes | yes | yes | yes (selected branch only; 5,000,000 region-node replay cap) | partial (lazy pure scalar `bool`/`i32`/`i64` branches; nested branches and branches in bounded loop bodies) | unsupported |
| `core.bool.assert` | yes | yes | yes | **unsupported** | **unsupported** | unsupported |
| Capabilities and effects (`core.i32.trace`) | yes | yes (fail-closed, re-checked per effect) | yes | partial (v0.3 receipts only: declared `Trace.Write` + trace node replayed as identity under a checked trusted assumption; the effect itself is not performed; other authorities/effects unsupported) | **unsupported** | unsupported |
| Receipts: make and verify | n/a | yes | yes | verify only, for the supported subset | no | not implemented |
| Experiment/Finding documents (`nova.experiment/0.1`, `nova.finding/0.1`) | n/a | n/a | yes (standalone `nova-experiment` validator) | not implemented | not implemented | not implemented |
| Formal proof artifacts / independent proof checker | proposal only | not implemented | not implemented | not implemented | not implemented | not implemented |

**Native AOT boundary.** `nova-native` is an experimental C11 bootstrap, not a general Core executor. The shared conformance runner reports out-of-subset fixtures as skipped, not passes. It accepts only scalar `i32`/`bool` constants and inputs, checked i32 add/sub/mul/div/rem; wrapping i32 add/sub/mul, i32 comparisons, boolean and/or/not/select, and graph-level `require`/`ensure`. Runtime arguments are positional; output is JSON. It does not support `i64`/`u64`/`f64`, arrays, strings/bytes, tensors, functions/imports/recursion, loops/regions, effects/capabilities, cross-compilation, stable ABI/FFI, debug symbols/source maps, or sandboxing. C11 is only the bootstrap lowering target; LLVM/MLIR/Cranelift selection remains deferred.

**Conditional-region boundary.** `core.region.if` is a narrow experimental v0.1 extension. Both named regions are validated, but only the selected region executes. Each region must have the same explicitly declared scalar inputs and one same-typed scalar `value` output. Pure conditional regions may nest to at most 16 levels. Recursive graph-reference cycles are rejected before execution or compilation. Regions may not declare capabilities/contracts or contain effects, loops, arrays, or implicit captures. The reference interpreter accounts selected-region nodes in its optional Budget; the Python backend does not enforce Budget. The browser verifier caps cumulative selected-region replay at 5,000,000 region-node evaluations and reports larger replays as `unsupported`. The WASM backend lazily lowers pure `bool`/`i32`/`i64` branches, including bounded nesting and use inside a loop body; `u64` is not a conditional-region state type. The backend rejects unsupported branch types and retains its existing loop/effect restrictions. This is not the general Core v1 control-flow model and does not change eager `core.bool.select`.

**Extreme-scale mean.** The browser verifier mirrors Python's exact-ratio fallback when `math.fsum` partial accumulation for `f64[] mean` overflows. It sums exact BigInt units of `2^-1074` and rounds the final ratio once; `f64[] sum` remains fail-closed near magnitude overflow and may be reported as `unsupported` rather than guessed.

**Categorical statistics (merged PR #167).** `core.stats.fisher_exact(a,b,c,d:i32)->f64` implements the two-sided probability<=observed Fisher exact convention with exact integer arithmetic; positive exact probabilities that underflow to binary64 zero fail closed. `core.stats.chi_square(a,b,c,d:i32)->f64` implements the Pearson 2x2, df=1 upper-tail p-value without continuity correction using a fixed-precision Decimal algorithm for Q(1/2,x), with no libm `erf`/`erfc`/`exp`/`log` calls; binary64 underflow fails closed. `core.stats.bootstrap_ci.median(x:f64[], resamples:i32, seed:i32, alpha:f64)->f64[]` uses the deterministic SplitMix64 percentile-bootstrap stream and an overflow-safe median midpoint. These operations are supported by the validator, reference interpreter, and Python backend; the browser verifier also replays deterministic `f64a.rank`, `f64a.corr.pearson`/`corr.spearman`, `f64a.var.sample`/`std.sample`/`append`, `stats.cohens_d`, `scan.corr.r`/`scan.spearman.r`, `fisher_exact`, and `chi_square`, and bounded seeded `core.stats.power.two_proportion`/`core.stats.mde.two_proportion` (same default input/work limits, 5,000,000-unit browser replay cap). Other PRNG-dependent statistics (including `bootstrap_ci.median`, permutation, and scan resampling) remain unsupported in the browser; WASM remains unsupported and must reject/report unsupported. Independent stdlib-only reference implementation is in `tools/stats_reference_oracle.py` (PR #171); S2-3/S2-5 remain partial, not complete.

**Receipt schema.** `nova.receipt/0.1` (plain), `nova.receipt/0.2` (graphs with `ensures`), and optional `nova.receipt/0.3` (graphs that declare capabilities/effects) are closed schemas. `verify_receipt` (Python) accepts only the top-level fields `format`, `graph`, `module`, `inputs`, `result`, `digests`, `backends`, and: for `0.2` `contracts`; for `0.3` `trustedBase`, `assumptions`, and `contracts` only when the selected graph declares `ensures`. All versions require `backends` to be exactly `["interpreter", "python"]` in that order. Any other top-level field is rejected with one `Unknown receipt field 'x'.` message per unknown field, sorted. A `0.1` receipt cannot carry `contracts`. In `0.3`, `trustedBase` records `validator`, `numericKernel`, and `runtime` identities (`name` + `version`); `assumptions` must match the graph's effectful steps exactly and mark each supported `core.i32.trace` step (`trace.write`) as a host-granted capability whose external output is outside the receipt. Every field except `format`/`backends` digests is covered by SHA-256. These declarations are metadata and explicit trust, not a signature, proof of host honesty, or proof of who created the receipt; the browser verifier checks the same schema and replays the supported trace subset as identity under those assumptions without performing an effect.

**Experiment/Finding boundary.** `src/nova/experiment.py` validates strict `nova.experiment/0.1` and `nova.finding/0.1` interchange documents only; JSON Schema sketch files live in `docs/schemas/`. A finding binds the canonical experiment digest, must cover the declared comparison family, and its corrected p-values are recomputed from the declared Bonferroni or Benjamini-Hochberg correction. Reviewed findings require the experiment document. The validator does not execute statistical tests, verify data provenance beyond a supplied hash, replay archives, or prove scientific claims.

**Static contract proof boundary.** `python -m nova.contracts` reports declared contracts and runs an incomplete, sound abstract interpretation for a restricted subset: pure scalar `bool`/`i32` graphs with constants, inputs, interval-safe checked arithmetic, comparisons, and boolean `and`/`or`/`not`/`select`, where preconditions directly compare an input to a constant (also through `and`/`or`/`not`). It proves ensures as `proven`, finds definitely false ensures as `disproven`, marks contradictory preconditions `vacuous`, and leaves every other case `unproved`. It is not a general theorem prover, SMT integration, proof checker, or evidence of program correctness beyond this fragment; run-time contract checks remain authoritative for executions.

**Formal proof boundary.** The proof-artifact RFC and its candidate JSON envelope schema are design-only. The schema checks data shape, not theorem validity. No NOVA executor currently checks machine-readable theorem proofs, and no compiler backend is formally proved to preserve Core semantics. `require`/`ensure` are runtime checks for the specific execution; a receipt is reproducibility evidence only. See [Proof artifacts and verification claims](PROOF-ARTIFACTS-001.md).

**Receipt verification differs.** The Python `verify_receipt` returns a `list[str]` of problems (an empty list means the receipt reproduces) and re-executes the receipt on the interpreter and Python backend. The browser verifier returns `{status, problems, contracts}` and re-executes only with its own JavaScript interpreter; unknown top-level fields are reported as `Unknown receipt field 'x'.` problems by Python and as `unsupported` by the browser, and unknown module/graph/node fields surface as `NovaError` problems in Python and as `unsupported` in the browser.

**WASM backend.** `src/nova/wasm.py` (experimental, `partial`) supports scalar `bool`, `i32`, `i64`, and `u64` operations, contracts, `core.loop.fold` for its validated state types (`bool`/`i32`/`i64`), lazy pure `core.region.if` branches for `bool`/`i32`/`i64`, and one narrow `f64[]` array path: one input → row-major `core.f64m.transpose` → one output. The transpose ABI uses host-planned wasm32 memory, finite little-endian binary64, positive dimensions, exact shape, `max_array_length`, `max_matrix_work`, and a 64-MiB aggregate batch-memory cap. Matrix multiplication, scalar `f64`, and general array graphs remain unsupported. Scalar `u64` arithmetic, comparisons, and checked casts use unsigned i64 opcodes; `u64` is not accepted as loop/region state. Conditional regions may nest to the validated depth limit and may appear in a bounded loop body; unsupported branch types, effects, and other unsupported operations still raise `WasmUnsupported`. It needs `node` to run code, is not a sandbox, and its hand-written encoder is part of the trusted base.

**Loop boundary.** `core.loop.fold` is a partial experimental extension supported by the validator, reference interpreter, and Python backend; its `max_iters` must be an integer from 1 through 1,000,000,000, and reaching that limit while the loop still continues is an error, never silent truncation. The NOVA Text parser rejects decimal `max_iters` tokens longer than the supported limit's digit count before calling `int()`. The browser verifier supports loop replay up to 5,000,000 body-node evaluations, after which it reports `unsupported`. Loop bodies in the reference interpreter and Python backend may use scalar `bool`, `i32`, `i64`, `f64` values and bounded text state `str`/`bytes` (WASM and browser remain scalar-only), with no arrays, capabilities, contracts, or nested loops. The body must output `continue` and may output `next_<state>` only for state variables it changes; omitted next-state outputs carry their current values forward unchanged. This keeps unchanged state concise without making state implicit or permitting undeclared variables. Each loop body iteration is limited by the remaining cell budget: the body execution receives `Budget(max_cells=budget.max_cells - cells)`, and body results do not accumulate across iterations.

**Type caveat.** The validator accepts a few additional constant-only types (`u32`, `f32`) that are not general input or operation types. `i64` and `u64` are general typed values in the validator/reference interpreter/Python backend/browser verifier; WASM also supports scalar `u64` arithmetic, comparisons, and checked casts, but not `u64` loop/region state or arrays. `str` is supported as an input/constant type and by `core.str.normalize_arabic.arabic_1` in the validator/reference interpreter/Python backend only (browser/WASM unsupported). The `f32` constant path does not yet establish binary32 rounding semantics. See [TYPE-OPERATION-MATRIX.md](TYPE-OPERATION-MATRIX.md).

**Limits vs budgets.** `Limits` bound the cost of *validating* hostile input (nodes, identifiers, array length,
permutations, permutation work). `Budget` (steps, estimated work units, result cells) bounds *execution* in the reference interpreter only (`--max-steps`, `--max-work`, `--max-cells`); the Python backend and browser verifier do not enforce it, with memory counted abstractly in cells, not bytes. Loop body iterations are limited by the remaining cells and body results do not accumulate across iterations.

<div dir="rtl" lang="ar">

**حدود AOT الأصلي:** `nova-native` مسار تجريبي يولّد C11 ثم يستدعي مترجم C المضيف، ويقتصر على قيم `i32` و`bool` والعمليات والعقود المحددة في الجدول. لا يدعم الأنواع العريضة أو المصفوفات أو الحلقات والمناطق أو الآثار والصلاحيات أو الربط الثنائي المستقر أو الترجمة العابرة للمنصات أو التصحيح أو العزل الآمن؛ واختيار LLVM/MLIR/Cranelift لم يُحسم.


يبيّن الجدول ما يقبله كل منفّذ اليوم. راجع [مصفوفة الأنواع والعمليات التفصيلية](TYPE-OPERATION-MATRIX.md). **القاعدة:** أي إيصال لا يستطيع متحقق المتصفح إعادة تنفيذه كاملًا يُعرض «غير مدعوم» وليس «متحقَّق» أبدًا. و`Limits` تقيّد كلفة **التحقق** من مدخلات عدائية، أما ميزانية التنفيذ الاختيارية (عدد الخطوات وتقدير وحدات العمل وخلايا النتائج) فموجودة للمفسّر المرجعي فقط (`--max-steps` و`--max-work` و`--max-cells`؛ وكل تكرار لجسم الحلقة محدود بالخلايا المتبقية ولا تتراكم نتائج الجسم عبر التكرارات)؛ ويفرض متحقق المتصفح سقفاً مستقلاً لإعادة تشغيل الحلقات قدره 5 ملايين تقييم لعقد جسم الحلقة. ليست هذه حدوداً للوقت الفعلي أو استهلاك المعالج أو الذاكرة؛ وميزانية الذاكرة والعزل المفروض من نظام التشغيل ما زالا غير متاحين.

**حدود المناطق الشرطية:** `core.region.if` امتداد تجريبي ضيق في v0.1. يتحقق المدقق من المنطقتين، لكن التنفيذ يشغّل المنطقة المختارة فقط. يجب أن تتطابق مدخلات المنطقتين الصريحة وأن تعيدا قيمة مفردة من النوع نفسه. يُسمح بتداخل الشروط الخالصة حتى 16 مستوى، وتُرفض دورات مراجع الرسوم قبل التنفيذ أو الترجمة. لا تسمح المناطق بصلاحيات أو عقود أو آثار أو حلقات أو مصفوفات أو التقاط ضمني لقيم الرسم الخارجي. يحسب المفسّر المرجعي عقد المنطقة المختارة ضمن ميزانيته الاختيارية، بينما لا يفرض Python backend ميزانية `Budget`. يقيّد متحقق المتصفح إعادة التشغيل التراكمي بحد 5 ملايين تقييم لعقد المناطق المختارة ثم يعرض `unsupported`. أما WASM فيدعم عمليات `u64` المفردة، لكنه ينفّذ الفروع الخالصة من الأنواع `bool` و`i32` و`i64` كسولًا، بما في ذلك التداخل واستخدام الشرط داخل جسم الحلقة؛ ويرفض أنواع الفروع غير المدعومة مع الإبقاء على قيود الحلقات والآثار الحالية. هذا ليس نموذج تدفق التحكم العام لـCore v1 ولا يغيّر دلالة `core.bool.select` الحالية.

**حدود الحلقات:** يدعم المدقق والمفسر المرجعي وPython backend الامتداد التجريبي الجزئي `core.loop.fold`. يجب أن تكون `max_iters` عددًا صحيحًا من 1 إلى 1,000,000,000؛ وإذا بلغته الحلقة وما زالت مستمرة فهذا خطأ وليس قطعًا صامتًا للتنفيذ. يرفض محلّل NOVA Text رموز `max_iters` العشرية التي تتجاوز عدد أرقام الحد المدعوم قبل استدعاء `int()`. ويدعم متحقق المتصفح إعادة تشغيل الحلقات حتى 5 ملايين تقييم لعقد جسم الحلقة، ثم يرفض الحلقات الأطول بوصفها غير مدعومة. يقتصر جسم الحلقة في المفسر المرجعي وPython backend على قيم مفردة من `bool` و`i32` و`i64` و`f64` وحالة نصية محدودة `str`/`bytes` (يبقى WASM والمتصفح على القيم المفردة فقط)، ولا يسمح بالمصفوفات أو الصلاحيات أو العقود أو الحلقات المتداخلة. يجب إخراج `continue`، ويمكن إخراج `next_<state>` للمتغيرات التي تغيرت فقط؛ أما الحالة التي لا يظهر لها مخرج جديد فتحتفظ بقيمتها الحالية. هذا يقلل الكتابة دون جعل الحالة أو المتغيرات ضمنية. وكل تكرار لجسم الحلقة محدود بالخلايا المتبقية ولا تتراكم نتائج الجسم عبر التكرارات.

**تغطية الأعداد العائمة والمصفوفات في المتصفح:** يدعم المتحقق العمليات العددية على `f64` المفردة، والعمليات الأساسية على `f64[]`: `len` و`get` و`core.f64a.dot` و`sum` و`mean` و`min` و`max`، بحد أقصى مليون عنصر. ويطابق `mean` الحساب النسبي الدقيق الاحتياطي في Python عندما يفيض تجميع `math.fsum` الوسيط؛ إذ يجمع وحدات BigInt الدقيقة `2^-1074` ويقرّب النسبة النهائية مرة واحدة. أما `sum` فيظل مغلقًا بأمان قرب فيض مجموع المقادير وقد يُعرض «غير مدعوم» بدل التخمين. تدعم الواجهة أيضًا عمليتي المصفوفات المحدودتين `core.f64m.transpose` و`core.f64m.matmul`؛ وتظل بقية عمليات المصفوفات والعمليات الإحصائية المعتمدة على PRNG غير مدعومة؛ ويعيد المتصفح تشغيل fisher_exact وchi_square وp_adjust.bonferroni/bh وconfirm.bh وsplit.discovery/holdout. يقبل المتصفح ±2^53 بدقة في مواضع `f64`، لكنه يعرض الأعداد الصحيحة خارج هذا النطاق بوصفها «غير مدعومة» بدل تقريبها.

**حدود الإثبات الرسمي:** مسودة شهادات الإثبات تصميم فقط. لا يوجد حاليًا منفّذ في NOVA يتحقق من براهين آلية، ولا يوجد backend ثبت رسميًا أنه يحافظ على دلالات Core. تظل `require` و`ensure` فحوصًا وقت التشغيل للمدخلات المنفذة، والإيصال دليلًا على قابلية إعادة التنفيذ فقط. راجع [مسودة شهادات الإثبات](PROOF-ARTIFACTS-001.md).

**مخطط الإيصال وإعلان المنفّذات:** يشترط التنسيقان `nova.receipt/0.1` و`nova.receipt/0.2` وجود الحقل `backends` بالقائمة المرتبة المطابقة تمامًا `["interpreter", "python"]`. ويضيف التنسيق `0.2` حقل `contracts`، بينما لا يسمح التنسيق `0.1` به. يتحقق Python من الإيصال بإعادة تشغيل المفسّر ومنفّذ Python، أما المتصفح فيعيد التشغيل داخل JavaScript فقط ويتحقق من صحة الإعلان؛ ولا يعد ذلك توقيعًا أو إثباتًا لهوية منشئ الإيصال.

</div>


### S2-5 two-proportion power (partial)

`core.stats.power.two_proportion` and `core.stats.mde.two_proportion` are implemented in the Python interpreter, compiled Python backend, and browser verifier. The browser verifier reproduces the exact SplitMix64 stream, 53-bit Bernoulli thresholds, exact rational Fisher p-value comparison against the exact binary64 alpha, and the 24-step common-random-numbers MDE bisection; it enforces the same input and default work limits and reports `unsupported` beyond its 5,000,000-unit replay budget. WASM remains unsupported and must reject both operations. The independent oracle verifies the Python paths, and browser receipts are checked against Python output, including edge grids and invalid inputs.

<div dir="rtl" lang="ar">

### قدرة اختبار النسبتين في S2-5 (تنفيذ جزئي)

تعمل العمليتان `core.stats.power.two_proportion` و`core.stats.mde.two_proportion` في المفسّر وواجهة Python المترجمة ومتحقق المتصفح. يعيد متحقق المتصفح تدفق SplitMix64 وعتبات برنولي ذات 53 بت ومقارنة p الكسرية الدقيقة مع alpha الثنائية الدقيقة وبحث MDE الثنائي في 24 خطوة بأرقام عشوائية مشتركة؛ ويفرض حدود المدخلات والعمل الافتراضية نفسها، ويبلّغ `unsupported` إذا تجاوزت ميزانية إعادة التشغيل 5,000,000 وحدة. يبقى WASM غير داعم ويجب أن يرفض العمليتين. تغطي مقارنات المرجع المستقل مسارات Python، وتُفحص إيصالات المتصفح مقابل مخرجات Python بما يشمل الحالات الحدية والمدخلات غير الصالحة.

</div>


### S1-4 matrix runtime (partial)

`core.f64m.transpose` and `core.f64m.matmul` are implemented in the Python interpreter, compiled Python backend, and browser verifier over explicit row-major `f64[]` shapes. WASM remains unsupported. Matrix work is bounded by `Limits.max_matrix_work`; output cells are bounded by `max_array_length`. This is not first-class matrix type support.


### S4-2 archive execution bridge (partial)

`nova.archive.execute_archive_graph` accepts a validated OBS archive, a caller-supplied NOVA graph, and explicit input-name-to-path bindings restricted to `raw`/`measurements`. `f64[]` bindings require an explicit shape and use the X-3 extractor; scalar bindings are exact-type checked. `receipt_to_archive` verifies a receipt before appending it under `analysis.receipt`. No automatic graph inference, archive-only replay, or Explorer UI is implemented.

<!-- BEGIN GENERATED OPERATION PASSPORTS -->
## Generated operation-level passports

Generated by tools/generate_support_matrix.py from the Core, WASM, native and browser registries.
These rows describe declared registration/signature subsets, not a claim of cross-backend semantic equivalence.

| Operation | Validator | Interpreter | Python | Browser | WASM | Native C11 |
|---|---:|---:|---:|---:|---:|---:|
| core.async.map | yes | yes | yes | no | no | no |
| core.bool.and | yes | yes | yes | yes | yes | yes |
| core.bool.assert | yes | yes | yes | no | no | no |
| core.bool.not | yes | yes | yes | yes | yes | yes |
| core.bool.or | yes | yes | yes | yes | yes | yes |
| core.bool.select | yes | yes | yes | yes | yes | yes |
| core.bytes.concat | yes | yes | yes | no | no | no |
| core.bytes.eq | yes | yes | yes | no | no | no |
| core.bytes.from_str | yes | yes | yes | no | no | no |
| core.bytes.get | yes | yes | yes | no | no | no |
| core.bytes.len | yes | yes | yes | no | no | no |
| core.bytes.slice | yes | yes | yes | no | no | no |
| core.clock.now_ms | yes | yes | yes | no | yes | no |
| core.concurrent.map | yes | yes | yes | no | no | no |
| core.db.sqlite.roundtrip | yes | yes | yes | no | no | no |
| core.f64.abs | yes | yes | yes | yes | no | no |
| core.f64.add | yes | yes | yes | yes | no | no |
| core.f64.div | yes | yes | yes | yes | no | no |
| core.f64.eq | yes | yes | yes | yes | no | no |
| core.f64.ge | yes | yes | yes | yes | no | no |
| core.f64.gt | yes | yes | yes | yes | no | no |
| core.f64.le | yes | yes | yes | yes | no | no |
| core.f64.lt | yes | yes | yes | yes | no | no |
| core.f64.mul | yes | yes | yes | yes | no | no |
| core.f64.ne | yes | yes | yes | yes | no | no |
| core.f64.neg | yes | yes | yes | yes | no | no |
| core.f64.sqrt | yes | yes | yes | yes | no | no |
| core.f64.sub | yes | yes | yes | yes | no | no |
| core.f64a.append | yes | yes | yes | yes | no | no |
| core.f64a.corr.pearson | yes | yes | yes | yes | no | no |
| core.f64a.corr.spearman | yes | yes | yes | yes | no | no |
| core.f64a.dot | yes | yes | yes | yes | no | no |
| core.f64a.get | yes | yes | yes | yes | no | no |
| core.f64a.len | yes | yes | yes | yes | no | no |
| core.f64a.max | yes | yes | yes | yes | no | no |
| core.f64a.mean | yes | yes | yes | yes | no | no |
| core.f64a.min | yes | yes | yes | yes | no | no |
| core.f64a.rank | yes | yes | yes | yes | no | no |
| core.f64a.std.sample | yes | yes | yes | yes | no | no |
| core.f64a.sum | yes | yes | yes | yes | no | no |
| core.f64a.var.sample | yes | yes | yes | yes | no | no |
| core.f64m.matmul | yes | yes | yes | yes | no | no |
| core.f64m.transpose | yes | yes | yes | yes | yes | no |
| core.file.read.bytes | yes | yes | yes | no | no | no |
| core.i32.add.checked | yes | yes | yes | yes | yes | yes |
| core.i32.add.wrapping | yes | yes | yes | yes | yes | yes |
| core.i32.div.checked | yes | yes | yes | yes | yes | yes |
| core.i32.eq | yes | yes | yes | yes | yes | yes |
| core.i32.ge | yes | yes | yes | yes | yes | yes |
| core.i32.gt | yes | yes | yes | yes | yes | yes |
| core.i32.le | yes | yes | yes | yes | yes | yes |
| core.i32.lt | yes | yes | yes | yes | yes | yes |
| core.i32.mul.checked | yes | yes | yes | yes | yes | yes |
| core.i32.mul.wrapping | yes | yes | yes | yes | yes | yes |
| core.i32.ne | yes | yes | yes | yes | yes | yes |
| core.i32.rem.checked | yes | yes | yes | yes | yes | yes |
| core.i32.sub.checked | yes | yes | yes | yes | yes | yes |
| core.i32.sub.wrapping | yes | yes | yes | yes | yes | yes |
| core.i32.to_f64 | yes | yes | yes | yes | no | no |
| core.i32.to_i64 | yes | yes | yes | yes | yes | no |
| core.i32.trace | yes | yes | yes | yes | no | no |
| core.i64.add.checked | yes | yes | yes | yes | yes | no |
| core.i64.div.checked | yes | yes | yes | yes | yes | no |
| core.i64.eq | yes | yes | yes | yes | yes | no |
| core.i64.ge | yes | yes | yes | yes | yes | no |
| core.i64.gt | yes | yes | yes | yes | yes | no |
| core.i64.le | yes | yes | yes | yes | yes | no |
| core.i64.lt | yes | yes | yes | yes | yes | no |
| core.i64.mul.checked | yes | yes | yes | yes | yes | no |
| core.i64.ne | yes | yes | yes | yes | yes | no |
| core.i64.rem.checked | yes | yes | yes | yes | yes | no |
| core.i64.sub.checked | yes | yes | yes | yes | yes | no |
| core.i64.to_i32.checked | yes | yes | yes | yes | yes | no |
| core.i64.to_u64.checked | yes | yes | yes | yes | yes | no |
| core.net.http.get | yes | yes | yes | no | no | no |
| core.net.tcp.echo | yes | yes | yes | no | no | no |
| core.platform.info | yes | yes | yes | no | no | no |
| core.random.u64 | yes | yes | yes | no | yes | no |
| core.stats.bootstrap_ci.corr | yes | yes | yes | yes | no | no |
| core.stats.bootstrap_ci.mean | yes | yes | yes | yes | no | no |
| core.stats.bootstrap_ci.mean_diff | yes | yes | yes | yes | no | no |
| core.stats.bootstrap_ci.median | yes | yes | yes | yes | no | no |
| core.stats.chi_square | yes | yes | yes | yes | no | no |
| core.stats.cohens_d | yes | yes | yes | yes | no | no |
| core.stats.confirm.bh | yes | yes | yes | yes | no | no |
| core.stats.fisher_exact | yes | yes | yes | yes | no | no |
| core.stats.mde.two_proportion | yes | yes | yes | yes | no | no |
| core.stats.p_adjust.bh | yes | yes | yes | yes | no | no |
| core.stats.p_adjust.bonferroni | yes | yes | yes | yes | no | no |
| core.stats.permutation_test.corr | yes | yes | yes | yes | no | no |
| core.stats.permutation_test.mean_diff | yes | yes | yes | yes | no | no |
| core.stats.permutation_test.spearman | yes | yes | yes | yes | no | no |
| core.stats.power.two_proportion | yes | yes | yes | yes | no | no |
| core.stats.scan.corr.p | yes | yes | yes | yes | no | no |
| core.stats.scan.corr.r | yes | yes | yes | yes | no | no |
| core.stats.scan.spearman.p | yes | yes | yes | yes | no | no |
| core.stats.scan.spearman.r | yes | yes | yes | yes | no | no |
| core.stats.split.discovery | yes | yes | yes | yes | no | no |
| core.stats.split.holdout | yes | yes | yes | yes | no | no |
| core.str.concat | yes | yes | yes | no | no | no |
| core.str.eq | yes | yes | yes | no | no | no |
| core.str.from_bytes | yes | yes | yes | no | no | no |
| core.str.from_i32 | yes | yes | yes | no | no | no |
| core.str.get | yes | yes | yes | no | no | no |
| core.str.len | yes | yes | yes | no | no | no |
| core.str.normalize_arabic.arabic_1 | yes | yes | yes | no | no | no |
| core.str.parse_i32 | yes | yes | yes | no | no | no |
| core.str.slice | yes | yes | yes | no | no | no |
| core.stream.f64.window.mean | yes | yes | yes | no | no | no |
| core.stream.f64.window.sum | yes | yes | yes | no | no | no |
| core.tensor.f64.flatten | yes | yes | yes | no | no | no |
| core.tensor.f64.index | yes | yes | yes | no | no | no |
| core.tensor.f64.reshape | yes | yes | yes | no | no | no |
| core.tensor.f64.shape | yes | yes | yes | no | no | no |
| core.text.ngram.frequency | yes | yes | yes | no | no | no |
| core.text.token.frequency | yes | yes | yes | no | no | no |
| core.u64.add.checked | yes | yes | yes | yes | yes | no |
| core.u64.div.checked | yes | yes | yes | yes | yes | no |
| core.u64.eq | yes | yes | yes | yes | yes | no |
| core.u64.ge | yes | yes | yes | yes | yes | no |
| core.u64.gt | yes | yes | yes | yes | yes | no |
| core.u64.le | yes | yes | yes | yes | yes | no |
| core.u64.lt | yes | yes | yes | yes | yes | no |
| core.u64.mul.checked | yes | yes | yes | yes | yes | no |
| core.u64.ne | yes | yes | yes | yes | yes | no |
| core.u64.rem.checked | yes | yes | yes | yes | yes | no |
| core.u64.sub.checked | yes | yes | yes | yes | yes | no |
| core.u64.to_i64.checked | yes | yes | yes | yes | yes | no |

Registered operation counts: validator 128/128; interpreter 128/128; python 128/128; browser 95/128; wasm 47/128; native_c11 18/128.

A no means the executor must reject/report this operation as unsupported. The WASM/native columns also enforce the corresponding backend type subset. Effectful operations retain their explicit host-grant requirements; the passport never implies ambient authority.

<!-- END GENERATED OPERATION PASSPORTS -->
