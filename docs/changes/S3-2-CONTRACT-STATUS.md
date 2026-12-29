# S3-2 contract status reconciliation — File.Read partial / Audio.Read blocked

## Change
- Updated the S3-2 contract document to distinguish the 2026-12-25 historical proposal baseline from the current bounded File.Read implementation.
- Removed stale claims that Core has no bytes type, that File.Read is unregistered, or that no read conformance tests exist.
- Recorded the current facts: Core bytes exists; `core.file.read.bytes` is registered; a one-shot File.Read host adapter uses an explicit scoped grant and bounded path/read rules; Audio.Read, general expiry/delegation wire format, long-lived handles, audio formats and process sandbox guarantees remain open.
- Updated `tests/test_s3_2_contract_doc.py` to enforce this current status while retaining the no-sandbox/no-determinism-overclaims checks.

## Verification
The previous CI failure was `test_no_overclaims` expecting an obsolete sentence that said File.Read was not implemented. The test also contained outdated bytes/type dependency assertions. New assertions check the live main baseline and reject the stale claims. CI on this PR is pending; no pass is claimed yet.

## العربية
تمت مواءمة عقد S3-2 مع الحالة الفعلية: نوع bytes موجود، وعملية `core.file.read.bytes` مسجلة، وتوجد قراءة ملفات محدودة بصلاحية ونطاق صريحين. لا تزال Audio.Read وتنسيقات الصوت وعقود الانتهاء والتفويض والمقابض طويلة العمر غير منفذة. عُدّل اختبار الوثيقة ليتحقق من هذه الحالة بدل اشتراط عبارة قديمة تنفي وجود File.Read. لا يوجد ادعاء بعزل نظام التشغيل أو اكتمال العقد.

STATUS: partial — File.Read slice implemented; Audio.Read and broader lifecycle contract remain blocked.
