# S4-2 Explicit Archive-to-Graph and Receipt Export Contract

**Status:** Partial runtime bridge. This is explicit caller-directed binding, not automatic observation interpretation.

## Archive to executable graph

`nova.archive.execute_archive_graph(archive_bytes, module_source, record_id, bindings, graph_name=None)`:

1. Parses and validates the complete `NOVA-OBS-ARCHIVE/0.1` archive with `nova.obs.read_archive`.
2. Selects exactly one observation by id.
3. Validates the supplied NOVA module and selected graph.
4. Requires one explicit binding for every graph input and rejects missing/extra binding names.
5. Restricts paths to the observation's `raw` or `measurements` fields. Path tokens are bounded and reject prototype-pollution keys.
6. Requires an explicit JSON shape for each `f64[]` binding; X-3 extraction validates finite values and exact shape.
7. Accepts scalar `bool`, `str`, `i32`, `i64`, `u64`, and `f64` only when the source value exactly matches the declared type/range. No coercion, unit conversion, reshape, or inference occurs.
8. Creates a standard NOVA receipt and verifies it with the existing receipt verifier before returning it.

## Graph receipt to archive

`nova.archive.receipt_to_archive(archive_bytes, receipt, title, exported_at)` verifies the receipt before appending a new `NOVA-OBS/0.1` record. The receipt is stored as data under `analysis.receipt`, and the record provenance stores receipt/module digests and graph name. The archive's `compatibility.novaCoreGraph` remains false: the archive is still a data interchange format, not an executable module. Duplicate receipt records are rejected.

## Limits and non-claims

- This bridge requires a caller-supplied NOVA graph and explicit per-input path bindings; it does not infer a graph from an observation.
- Paths cannot read hypothesis, analysis, references, or provenance as graph inputs.
- `f64[]` is the only supported array binding; `bytes` and arbitrary nested objects are unsupported.
- Receipts establish reproducibility under the declared NOVA executors, not truth, authorship, or hypothesis validity.
- This does not implement S4-3 independent replay from archive alone, Explorer UI integration, or automatic graph generation.

## العربية

**الحالة:** جسر تنفيذي جزئي يعتمد على ربط صريح يقدمه المستدعي، ولا يفسر الملاحظات تلقائيًا.

تقرأ `execute_archive_graph` أرشيف الملاحظات وتتحقق منه، وتختار سجلًا واحدًا بالمعرّف، ثم تتطلب رسم NOVA محددًا وربطًا صريحًا لكل مدخل. تقتصر المسارات على `raw` و`measurements`. تتطلب مدخلات `f64[]` شكلًا صريحًا وتخضع لفحص X-3 للقيم والأبعاد؛ وتُقبل الأنواع المفردة فقط إذا طابقت القيمة النوع والمجال تمامًا. لا يوجد تحويل ضمني أو استنتاج للوحدات أو إعادة تشكيل.

تتحقق `receipt_to_archive` من الإيصال قبل إضافته كسجل `NOVA-OBS/0.1` جديد تحت `analysis.receipt`، مع بصمات المصدر والرسم. يظل `compatibility.novaCoreGraph` مساويًا لـfalse؛ فالأرشيف لا يتحول إلى وحدة تنفيذية.

لا تنفذ هذه الشريحة توليد الرسم تلقائيًا، أو إعادة التشغيل المستقلة S4-3 من الأرشيف وحده، أو واجهة Explorer. قابلية إعادة الإنتاج لا تثبت الحقيقة أو هوية المؤلف أو صحة الفرضية.
