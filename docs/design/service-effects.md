# Service effects: needs and providers

**Status: experimental (U3-7).**

Idea taken from the Blood language's `needs` / `provide` (read from its README, v0.0.19). NOVA already had the first
half: a graph declares the authorities it needs in `capabilities`, and the validator rejects any effect that is not
declared. What was missing is a named, recorded provider for each need.

## What exists

`src/nova/services.py`:

- `needs(module, graph)` lists the declared capability name to authority map.
- `RecordingTrace` (`Trace.Write`) collects traced values. `FixtureFiles` (`File.Read`) serves a fixed set of files
  from a private temporary directory that is removed after the run.
- `run_with_providers(module, {capability: provider}, inputs)` runs the graph only if every need has a provider
  with the matching authority and no provider is unused. It returns the outputs, one record per provider (name,
  version, authority, SHA-256 of its configuration) and a digest of those records.

A replay compares `providers_sha256` to know it used the same providers. Different fixture content gives a different
digest.

## Rules

- A missing provider is `nova.capability.missing`, a wrong authority is `nova.capability.authority_mismatch`, an unused
  provider is `nova.validation.invalid_input`. Nothing runs in any of these cases.
- Fixture paths must use canonical relative POSIX syntax (no absolute paths, backslashes, drive/stream colons,
  empty/dot/dot-dot components, trailing/double separators) and contain bytes. File/parent path collisions are rejected
  before creating the temporary directory. Reads still go through the existing scoped `File.Read` checks, so a graph
  cannot read outside the fixture root.
- Providers do not widen what the validator allows. Real host access stays behind the explicit capability grant.

## Clock, randomness and provider receipts (2026-12-30)

`core.clock.now_ms` (authority `Clock.Read`) and `core.random.u64` (authority `Random.Read`) return a u64 from the
granted provider. `FixedClock` and `SeededRandom` are deterministic providers. They run on the interpreter and
compiled-Python backends; other backends reject them.

`make_provided_receipt` records the module, inputs, outputs and providers in `nova.provided-receipt/0.1`;
`verify_provided_receipt` replays it. The existing `nova.receipt` formats are unchanged and refuse clock and random
graphs.


## Provider metadata preflight

Before any provider is opened or the graph is executed, NOVA validates and snapshots the provider's identity and configuration. A provider must expose a non-empty name and authority, a positive integer version, callable `config`, `open`, and `close` methods, and a configuration mapping that can be canonically serialized. Invalid provider metadata is rejected with `nova.validation.invalid_input` before an effect can run. The provider records and configuration digests used in the result/receipt are the pre-execution snapshots; they are not recomputed after providers close. Every opened provider must also return an actual `Capability` handle with the declared authority; the graph is not executed until all opened handles pass that check. Cleanup attempts every opened capability and every provider even when one close operation fails. A cleanup failure after successful execution is reported after all cleanup attempts; when execution itself fails, cleanup errors do not mask the original execution error.

### الفحص المسبق لبيانات المزوّد

قبل فتح أي مزوّد أو تنفيذ الرسم، تتحقق NOVA من هوية المزوّد وإعداده وتحفظ نسخة ثابتة منهما. يجب أن يوفّر المزوّد اسمًا وصلاحية غير فارغين، وإصدارًا صحيحًا موجبًا، ودوال `config` و`open` و`close` قابلة للاستدعاء، وأن يعيد `config` خريطة قابلة للتسلسل المعياري. تُرفض البيانات غير الصالحة بالخطأ `nova.validation.invalid_input` قبل تنفيذ أي أثر. وتُستخدم سجلات المزوّدين وبصمات إعداداتهم المحفوظة قبل التنفيذ في النتيجة والإيصال، ولا يعاد حسابها بعد إغلاق المزوّدين. ويجب كذلك أن يعيد كل مزوّد مفتوح مقبض `Capability` فعليًا يحمل الصلاحية المعلنة؛ ولا يبدأ تنفيذ الرسم حتى تجتاز جميع المقابض هذا الفحص. تحاول NOVA إغلاق كل الصلاحيات المفتوحة وكل المزوّدين حتى عند فشل عملية إغلاق واحدة. فإذا نجح التنفيذ وأخفق الإغلاق، يُبلّغ عن خطأ الإغلاق بعد إتمام جميع المحاولات؛ أما إذا أخفق التنفيذ نفسه فلا يُحجب خطؤه الأصلي بأخطاء التنظيف.

## Limits

The provided receipt is not signed. `needs`/`provide` is a Python API, not NOVA Text syntax. `SeededRandom` is not
for keys or secrets, and there is no real host clock or random provider.

---

# آثار الخدمات: الاحتياجات والمزوّدات

**الحالة: تجريبية (U3-7).**

الفكرة من `needs` / `provide` في لغة Blood (قُرئ من README الإصدار v0.0.19). النصف الأول موجود في NOVA: الرسم يصرّح بالصلاحيات في `capabilities` والمدقق يرفض أي أثر غير مصرَّح. الناقص كان مزوّدًا مسمّى ومسجَّلًا لكل حاجة.

- `src/nova/services.py`: `needs` يسرد الاحتياجات، و`RecordingTrace` (`Trace.Write`) و`FixtureFiles` (`File.Read`) مزوّدان حتميان، و`run_with_providers` لا يشغّل إلا إذا وُجد لكل حاجة مزوّد بنفس الصلاحية ولا مزوّد زائد، ويعيد المخرجات وسجلًّا لكل مزوّد (الاسم والإصدار والصلاحية وSHA-256 لإعداده) وبصمة لهذه السجلات.
- مزوّد غائب = `nova.capability.missing`، صلاحية خاطئة = `nova.capability.authority_mismatch`، مزوّد زائد = `nova.validation.invalid_input`؛ ولا يعمل شيء في هذه الحالات. المزوّد لا يوسّع ما يسمح به المدقق. ويجب أن تكون مسارات الملفات بصياغة POSIX نسبية معيارية؛ تُرفض الصيغ البديلة وتعارض الملف مع مساره الأب قبل إنشاء الملفات المؤقتة.
- أُضيفت `core.clock.now_ms` و`core.random.u64` بمزوّدين حتميين، وإيصال `nova.provided-receipt/0.1` يسجل المزوّدين ويعيد التشغيل بهم.
- **حدود:** الإيصال غير موقّع، ولا صياغة `needs`/`provide` في NOVA Text، ولا مزوّد ساعة أو عشوائية حقيقي من الجهاز.
