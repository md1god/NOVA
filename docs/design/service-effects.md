# Service effects: needs and providers

**Status: experimental slice (U3-7, partial).**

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

## Limits (not done yet)

- Two providers only, one per effectful operation that exists today. There is no clock or random-number operation in
  NOVA, so there is no clock or random provider; they belong with those operations.
- The provider records are returned by this function. They are not yet written into receipts, so a signed receipt does
  not yet bind the providers.
- No NOVA Text syntax for `needs`/`provide`; it is a Python API.

---

# آثار الخدمات: الاحتياجات والمزوّدات

**الحالة: شريحة تجريبية (U3-7، جزئية).**

الفكرة من `needs` / `provide` في لغة Blood (قُرئ من README الإصدار v0.0.19). النصف الأول موجود في NOVA: الرسم يصرّح بالصلاحيات في `capabilities` والمدقق يرفض أي أثر غير مصرَّح. الناقص كان مزوّدًا مسمّى ومسجَّلًا لكل حاجة.

- `src/nova/services.py`: `needs` يسرد الاحتياجات، و`RecordingTrace` (`Trace.Write`) و`FixtureFiles` (`File.Read`) مزوّدان حتميان، و`run_with_providers` لا يشغّل إلا إذا وُجد لكل حاجة مزوّد بنفس الصلاحية ولا مزوّد زائد، ويعيد المخرجات وسجلًّا لكل مزوّد (الاسم والإصدار والصلاحية وSHA-256 لإعداده) وبصمة لهذه السجلات.
- مزوّد غائب = `nova.capability.missing`، صلاحية خاطئة = `nova.capability.authority_mismatch`، مزوّد زائد = `nova.validation.invalid_input`؛ ولا يعمل شيء في هذه الحالات. المزوّد لا يوسّع ما يسمح به المدقق. ويجب أن تكون مسارات الملفات بصياغة POSIX نسبية معيارية؛ تُرفض الصيغ البديلة وتعارض الملف مع مساره الأب قبل إنشاء الملفات المؤقتة.
- **حدود:** مزوّدان فقط (لا توجد عملية ساعة أو عشوائية في NOVA بعد)؛ سجلات المزوّدين لم تُكتب في الإيصالات بعد فلا يربطها إيصال موقّع؛ ولا صياغة `needs`/`provide` في NOVA Text (واجهة Python فقط).
