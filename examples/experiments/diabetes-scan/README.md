# Diabetes progression: split, scan, confirm in one program · مسح وتأكيد في برنامج واحد

**English.** Public data: scikit-learn's copy of the diabetes progression data (442 patients, 10 baseline features). The protocol was fixed before the run: 10 candidate correlations (feature vs progression); a 50/50 discovery/holdout split made *inside* the program (`core.stats.split.*`, seed 20261223); 999-permutation tests; Benjamini–Hochberg on the discovery half; confirmation on the holdout half (Bonferroni over the selection, same sign, `core.stats.confirm.bh`); and `adjusted_only` declared, so the validator guarantees that no raw p-value is an output.

Result: 8 of 10 features were selected on the discovery half and 6 were confirmed on the holdout half (`bmi`, `bp`, `s3`, `s4`, `s5`, `s6`). `age` and `sex` were not selected; `s1` and `s2` were selected but not confirmed.

**What this is and is not.** These associations (body mass index, blood pressure, serum measures vs disease progression) are already known; this run is a worked example that exercises the new operations end to end. **It is not a new discovery, and it does not close roadmap item 4g**, which needs a result that is not already known. Correlation here is not causation, and the 442 patients are a single sample.

**Checks.** The Pearson correlations on both halves match SciPy to 2.2e-16, using an independent re-implementation of the split rule (SplitMix64 Fisher–Yates) written separately from NOVA's. The receipt `diabetes.receipt.json` reproduces on the interpreter and the Python backend (it says "unchecked": the program has no contracts). The browser verifier reports it as unsupported (arrays). Regenerate with `python tools/make_diabetes_scan.py`.

<div dir="rtl" lang="ar">

**بالعربية.** بيانات عامة: نسخة scikit-learn من بيانات تقدّم مرض السكري (442 مريضًا و10 خصائص أساسية). البروتوكول ثُبّت قبل التشغيل: 10 ارتباطات مرشَّحة (كل خاصية مقابل التقدّم)؛ تقسيم 50/50 إلى اكتشاف وتحقق **داخل البرنامج** (`core.stats.split.*` والبذرة 20261223)؛ اختبارات تبديل بـ999 تبديلًا؛ تصحيح Benjamini–Hochberg على نصف الاكتشاف؛ تأكيد على نصف التحقق (Bonferroni على المختارين مع اتفاق الإشارة، `core.stats.confirm.bh`)؛ وإعلان `adjusted_only` فيضمن المدقّق أن لا قيمة p خام تخرج من البرنامج.

النتيجة: اختيرت 8 من 10 خصائص على نصف الاكتشاف وتأكدت 6 على نصف التحقق (`bmi` و`bp` و`s3` و`s4` و`s5` و`s6`). لم تُختَر `age` و`sex`؛ واختيرت `s1` و`s2` ولم تتأكدا.

**ما هذا وما ليس هو.** هذه الارتباطات (مؤشر كتلة الجسم وضغط الدم وقياسات المصل مقابل تقدّم المرض) معروفة سلفًا؛ التشغيل مثال تطبيقي يختبر العمليات الجديدة من البداية للنهاية. **ليس اكتشافًا جديدًا ولا يُغلق بند 4g** في الخارطة الذي يتطلب نتيجة غير معروفة. الارتباط ليس سببية، والمرضى الـ442 عيّنة واحدة.

**الفحوص.** ارتباطات بيرسون في النصفين تطابق SciPy حتى 2.2e-16 باستعمال إعادة تنفيذ مستقلة لقاعدة التقسيم كُتبت بمعزل عن NOVA. والإيصال `diabetes.receipt.json` يُعاد إنتاجه على المفسّر وعلى backend Python (ويقول «unchecked» لأن البرنامج بلا عقود). ومتحقق المتصفح يعرضه «غير مدعوم» (مصفوفات).

</div>
