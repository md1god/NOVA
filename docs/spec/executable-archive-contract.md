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
7. Accepts scalar `bool`, `str`, `i32`, `i64`, `u64`, and `f64` only when the source value exactly matches the declared type/range. Integer values bound to f64 must be exactly representable in binary64 or are rejected. No lossy coercion, unit conversion, reshape, or inference occurs.
8. Creates a standard NOVA receipt and verifies it with the existing receipt verifier. The return value is a closed `nova.archive-execution/0.1` envelope containing the receipt, the exact source archive SHA-256, the selected record id, explicit bindings, and a digest over receipt plus source metadata.

## Graph receipt to archive

`nova.archive.receipt_to_archive(archive_bytes, execution, title, exported_at)` verifies the receipt and re-resolves every binding against the exact source archive before appending a new `NOVA-OBS/0.1` record. The receipt is stored as data under `analysis.receipt`, and the record provenance stores receipt/execution/module digests, source archive digest, source record id, binding digest, and graph name. Export fails if the source archive bytes differ or the paths no longer reproduce the receipt inputs. The archive's `compatibility.novaCoreGraph` remains false: the archive is still a data interchange format, not an executable module. Duplicate receipt records are rejected.

## Limits and non-claims

- This bridge requires a caller-supplied NOVA graph and explicit per-input path bindings; it does not infer a graph from an observation.
- Paths cannot read hypothesis, analysis, references, or provenance as graph inputs.
- `f64[]` is the only supported array binding; `bytes` and arbitrary nested objects are unsupported.
- Receipts establish reproducibility under the declared NOVA executors, not truth, authorship, or hypothesis validity. The envelope digest is unkeyed integrity metadata, not a signature; a party can recompute it and no source authenticity is proven.
- This does not implement S4-3 independent replay from archive alone, Explorer UI integration, or automatic graph generation.

## العربية

**الحالة:** جسر تنفيذي جزئي يعتمد على ربط صريح يقدمه المستدعي، ولا يفسر الملاحظات تلقائيًا.

تقرأ `execute_archive_graph` أرشيف الملاحظات وتتحقق منه، وتختار سجلًا واحدًا بالمعرّف، ثم تتطلب رسم NOVA محددًا وربطًا صريحًا لكل مدخل. تقتصر المسارات على `raw` و`measurements`. تتطلب مدخلات `f64[]` شكلًا صريحًا وتخضع لفحص X-3 للقيم والأبعاد؛ وتُقبل الأنواع المفردة فقط إذا طابقت القيمة النوع والمجال تمامًا. لا يوجد تحويل ضمني أو استنتاج للوحدات أو إعادة تشكيل.

تتحقق `execute_archive_graph` من الإيصال وتعيد غلاف `nova.archive-execution/0.1` يربط الإيصال ببصمة SHA-256 للأرشيف الأصلي ومعرّف السجل ومسارات الربط. وتتحقق `receipt_to_archive` من الإيصال وتعيد حل المسارات على الأرشيف نفسه قبل إضافته كسجل `NOVA-OBS/0.1` جديد تحت `analysis.receipt`، مع بصمات الإيصال والتنفيذ والأرشيف والسجل ومسارات الربط والرسم. يظل `compatibility.novaCoreGraph` مساويًا لـfalse؛ فالأرشيف لا يتحول إلى وحدة تنفيذية.

لا تنفذ هذه الشريحة توليد الرسم تلقائيًا، أو إعادة التشغيل المستقلة S4-3 من الأرشيف وحده، أو واجهة Explorer. بصمة الغلاف غير موقعة؛ فهي تكشف التعديل العرضي فقط ولا تثبت أصالة المصدر. وقابلية إعادة الإنتاج لا تثبت الحقيقة أو هوية المؤلف أو صحة الفرضية.
