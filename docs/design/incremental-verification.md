# Incremental verification

**Status: experimental slice (U8-6, partial). A speed-up, not a proof.**

Idea taken from the Blood language's incremental `check`/`test` (read from its README, v0.0.19); NOVA's version is
stricter because a cached answer must never hide a failure.

## What exists

`src/nova/incremental.py` and `python -m nova.incremental validate FILE... [--cache DIR] [--full] [--audit N] [--seed S]`.

A result is stored under the SHA-256 of: the check kind, the exact bytes of the file, the options, and a stamp made of
the hash of every `src/nova/*.py` file. A change to any of them gives a different key, so an old entry is not reused.

## Rules

- A failing result is cached as failing. A check that raises is not cached.
- Each entry stores its key and the digest of its result; a truncated, edited or mismatched entry is a miss.
- `--full` ignores the cache. `--audit N` re-runs a seeded sample of hits in full and exits 1 on any difference.
- An unwritable cache directory only costs speed.

## Limits (not done yet)

- Only the `validate` check is wired in. Conformance, replay and receipt verification are not.
- The stamp hashes NOVA's Python sources only, not the Node verifier, the WASM runtime, the Python version or the
  operating system. Do not share a cache between machines or toolchains.
- A hit is evidence that the same inputs gave this answer earlier. It is as trustworthy as the audit sample, not more.
- No cache expiry or size limit yet.

---

# التحقق التزايدي

**الحالة: شريحة تجريبية (U8-6، جزئية). تسريع وليس برهانًا.**

الفكرة من الفحص التزايدي في لغة Blood (قُرئ من README الإصدار v0.0.19)، وهنا أشدّ: الإجابة المخزنة يجب ألا تخفي فشلًا أبدًا.

- النتيجة تُخزَّن تحت SHA-256 لنوع الفحص وبايتات الملف والخيارات وبصمة كل ملفات `src/nova/*.py`؛ أي تغيير يغيّر المفتاح.
- النتيجة الفاشلة تُخزَّن فاشلة؛ والفحص الذي يرمي استثناءً لا يُخزَّن؛ والمدخل التالف أو المعدَّل يُعدّ غيابًا لا نجاحًا.
- `--full` يتجاهل الذاكرة، و`--audit N` يعيد تشغيل عيّنة عشوائية ثابتة البذرة من الإصابات كاملةً ويفشل عند أي اختلاف.
- **حدود:** مربوط فحص `validate` فقط؛ البصمة لا تشمل المتحقق Node ولا WASM ولا إصدار Python ولا النظام، فلا تُشارَك الذاكرة بين أجهزة؛ والإصابة دليل بقدر عيّنة المراجعة فقط.

## Conformance and replay (2026-12-30)

`conformance` and `replay` are now cached too, and the stamp includes runtime tool versions. This supersedes any statement above that only `validate` is wired in.

أصبح `conformance` و`replay` يستخدمان الذاكرة المخبأة أيضًا، وتشمل البصمة إصدارات أدوات التشغيل.
