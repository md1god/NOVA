# ربط سجل العمليات بالاختبارات — المرحلة 0 (W0)

**تاريخ اللقطة:** 2026-12-25  
**خط أساس المصدر:** `0455318f1b9489ada1fe0b8097a41911dc90e038`  
**المنهج:** قراءة مباشرة لسجلات العمليات في `src/nova/core.py` و`src/nova/numeric.py` و`src/nova/int64.py`، مع قراءة أجسام الاختبارات المذكورة أدناه. هذه خريطة استاتيكية للمصدر والاختبارات، وليست تشغيلًا للاختبارات أو تقريرًا كاملًا عن تغطية الفروع.

## قواعد قراءة الأدلة

- **مباشر:** جسم اختبار تمت مراجعته ينشئ العملية المسجلة أو يستدعيها (أو يستدعي دالة تنفيذها المساعدة مع توضيح ذلك).
- **جزئي:** الاختبار يغطي مدخلات مختارة أو منفّذًا واحدًا أو جزءًا من عقد العملية فقط.
- **غير مثبت هنا:** أجسام الاختبارات التي تمت مراجعتها لا تثبت الحالة المطلوبة. هذا لا يثبت عدم وجود تغطية لها في اختبار أو corpus آخر.
- تكافؤ منفّذ Python المرجعي والمترجم ليس تكافؤًا مع WASM. دعم WASM يظل مجموعة جزئية منفصلة.

## عمليات الأعداد الصحيحة والمنطق في Core

| عائلة العمليات المسجلة | الأدلة التي تمت مراجعتها | التقييم / الفجوة المتبقية |
|---|---|---|
| `core.i32.add.checked` | `test_core.py::test_addition` و`test_checked_overflow_fails` | نجاح مباشر وفشل تجاوز النطاق؛ توجد كذلك حالات رفض بنيوية ونوعية للرسم. |
| `core.i32.div.checked` و`core.i32.rem.checked` | `test_core.py::DivisionSemanticsTests` تختبر الدالتين المساعدتين `i32_div` و`i32_rem` على شبكة قيم | دلالات الدوال المساعدة مختبرة، لكن هذا الصنف لا ينفذ عقدتي الرسم المسجلتين مباشرة. أضف اختبارات رسم للقسمة باتجاه الصفر، والقسمة على صفر، وحدود MIN/-1. |
| `core.i32.sub.checked` و`core.i32.mul.checked` | `test_pybackend.py::DifferentialTests::test_random_graphs_match_reference_interpreter` ينشئ 400 رسمًا ببذرة ثابتة ويختار من مجموعة تشمل العمليتين | يوجد تمرين تفاضلي عشوائي، لكن الاختبار لا يفرض عدّادًا لظهور كل عملية ولا يخصص لها حالات حدود. تظل حالات رسم صريحة للنجاح وتجاوز النطاق مطلوبة. |
| `core.i32.add.wrapping` و`sub.wrapping` و`mul.wrapping` | `WrappingSemanticsTests` تختبر الدالة المساعدة `wrap_i32` بمقارنتها مع ctypes؛ كما تتضمن مجموعة التوليد التفاضلي 400 رسم العمليات الثلاث | توجد تغطية مرجعية للدالة المساعدة وتمرين تفاضلي عشوائي لعقد الرسم؛ لكن لا يوجد عدّاد لكل عملية أو اختبار رسم حدودي مخصص لها. |
| `core.i32.eq/ne/lt/le/gt/ge` | `test_pybackend.py::DifferentialTests::test_random_graphs_match_reference_interpreter` يضم عمليات المقارنة الست في مجموعة العمليات العشوائية | يوجد تمرين تفاضلي عشوائي مع المرجع، لكن لا توجد جداول حقيقة حتمية لكل عملية أو حالات صريحة لحدود الأعداد الموقعة في الاختبارات التي تمت مراجعتها. |
| `core.bool.and/or/not` | `test_pybackend.py::DifferentialTests::test_random_graphs_match_reference_interpreter` يضم and/or/not في مجموعة العمليات العشوائية | يوجد تمرين تفاضلي عشوائي؛ لكن جداول الحقيقة الحتمية وضمان ظهور كل عملية على حدة لم يثبتا بعد. |
| `core.bool.select` | `test_numeric.py::Validation::test_select_works_for_floats_and_arrays` | اختيار الفرع false لمصفوفة مع تكافؤ منفّذي Python؛ لم يثبت هذا الاختبار فرع true أو الأنواع العددية الأخرى. |
| `core.bool.assert` | `test_numeric.py::Scalars::test_assert` | سلوك النجاح والفشل المباشر مع تكافؤ منفّذي Python. |
| `core.i32.trace` | `test_effects.py::EffectTests` تنفذ عقد trace مرتبة وتفحص المنح والسلطة الخاطئة والإلغاء وترتيب الآثار؛ و`test_pybackend.py::GeneratedSourceTests::test_revocation_checked_per_effect` يغطي منفّذ Python المترجم | توجد اختبارات مباشرة للمفسّر المرجعي واختبار إلغاء للمنفّذ المترجم. يلزم استكمال فحص دلالات الفشل بعد تنفيذ أثر جزئي وسلوك handler. |

## عمليات i64 والتحويلات

| عائلة العمليات المسجلة | الأدلة التي تمت مراجعتها | التقييم / الفجوة المتبقية |
|---|---|---|
| `core.i64.add/sub/mul/div/rem.checked` | `test_i64.py::I64Tests::test_checked_boundaries` و`test_division_truncates_toward_zero` | حدود مختارة مباشرة، وقسمة على صفر، وتجاوز نطاق، وتكافؤ المرجعي والمترجم لحالات النجاح. ليست مصفوفة حسابية شاملة. |
| `core.i64.eq/ne/lt/le/gt/ge` | لا تستدعي حالات `test_i64.py` التي تمت مراجعتها أي عملية مقارنة | تغطية كل عملية مقارنة غير مثبتة. |
| `core.i32.to_i64` و`core.i64.to_i32.checked` | لا يستدعي جسم `test_i64.py` الذي تمت مراجعته أي عملية تحويل | التحويل الموسع الدقيق والتحويل الضيق الناجح وحدود تجاوز النطاق غير مثبتة. |
| i64 في المتصفح | `test_i64.py` يفحص تحقق المتصفح من الإيصال عند توفر Node؛ كما يظهر `test_browser_i64.py` في الجرد | التحقق من الإيصال وحده لا يثبت أن كل عمليات الحساب والمقارنة والتحويل لـi64 منفذة ومختبرة مستقلًا في المتصفح. |

## عمليات f64 العددية والمصفوفات

| عائلة العمليات المسجلة | الأدلة التي تمت مراجعتها | التقييم / الفجوة المتبقية |
|---|---|---|
| `core.f64.add/mul/div` و`neg/abs/sqrt` و`eq` | `test_numeric.py::Scalars::test_arithmetic_and_compare` و`test_errors_are_never_nan_or_inf` | حالات نجاح وأخطاء مختارة مباشرة. لا تثبت هذه الحالات `sub` أو `ne` أو المقارنات الترتيبية. |
| `core.i32.to_f64` | `test_arithmetic_and_compare` | تحويل مباشر من i32 إلى f64. |
| `core.f64a.len/get/append/min/max/dot` | `test_min_max_len_get_append_dot` و`test_array_errors` و`test_append_respects_array_limit` | نجاح تمثيلي، وأخطاء الشكل والفهرس، وحد append. |
| `core.f64a.sum/mean/var.sample/std.sample` | `test_sum_is_exact_and_order_independent` و`test_mean_var_std_against_exact_oracles` وحالات المقاييس القصوى و`test_numeric_properties.py` | أدلة مباشرة للمراجع والخواص والحدود؛ التباين والانحراف المعياري يستخدمان دلالة العينة. |
| `core.f64a.corr.pearson` | `test_pearson_against_exact_oracle_and_edge_cases` و`test_numeric_properties.py` | مرجع دقيق وحالات الانحلال والمقاييس المتطرفة. |
| `core.f64a.rank` و`core.f64a.corr.spearman` | `test_spearman.py` و`test_numeric_properties.py` | تعريف الرتب عند التعادل وعلاقة ارتباط الرتب مختبران؛ لكن حالات `test_spearman.py` التي تمت مراجعتها لا تثبت استدعاء كل عملية من الرسم عبر سجل العمليات. |
| المصفوفات عمومًا و`core.f64a.append` | `test_numeric.py` مع اختبارات الخواص | توجد فحوص مختارة لأحجام المدخلات والثوابت؛ يظل اتساق تطبيق الحدود عبر كل نقاط الدخول مفتوحًا. |

## عائلات العمليات الإحصائية

| عائلة العمليات المسجلة | الأدلة التي تمت مراجعتها | التقييم / الفجوة المتبقية |
|---|---|---|
| `core.stats.permutation_test.corr` | `test_numeric.py::PermutationTests` | مرجع مستقل ببذور، وحتمية، وسلوك الإشارة والفرض الصفري، وحدود عدد التبديلات والعمل. |
| `core.stats.permutation_test.mean_diff` | `PermutationTests::test_mean_diff` و`test_mean_based_resampling_uses_overflow_resistant_means` | مرجع دقيق لعينة صغيرة وأخطاء الحد الأدنى للعينة؛ يمكن توسيع تغطية الحدود. |
| `core.stats.permutation_test.spearman` | `test_spearman.py` يفحص رفض قيمة p الخام في وضع adjusted-only؛ واختبار المسح يفحص قيم Spearman للمسح | التغطية العددية المرجعية للعملية المنفردة لم تثبت في الحالات التي تمت مراجعتها. |
| `core.stats.cohens_d` | `test_bootstrap.py::Effects` وحالة المقياس المتطرف في `test_numeric.py` | مرجع إحصائي مستقل، وحالات أخطاء، ومسارات مقاومة لتجاوز النطاق. |
| `core.stats.bootstrap_ci.mean` | `test_bootstrap.py` و`test_numeric.py` | الحتمية وترتيب المجال والتغطية التقريبية والتحقق من الوسائط ومتوسطات مقاومة للتجاوز. |
| `core.stats.bootstrap_ci.corr` و`mean_diff` | `test_numeric.py::Statistics::test_mean_based_resampling_uses_overflow_resistant_means` يغطي mean-diff؛ اختبارات bootstrap التي تمت مراجعتها تركز على mean | لم تثبت وحدة bootstrap التي تمت مراجعتها مراجع أو حالات حدية خاصة بفاصل الارتباط أو فرق المتوسط. |
| `core.stats.p_adjust.bonferroni/bh` | `test_numeric.py::PValues` و`test_adjusted.py` | أمثلة معروفة وخواص BH وقيم p غير الصحيحة وقبول/رفض انتقال adjusted-only. |
| `core.stats.scan.corr.r/p` | `test_scan.py` | تكافؤ الأعمدة، والأشكال غير الصحيحة، وميزانية العمل، وحماية هدف فارغ مع عدد أعمدة كبير. |
| `core.stats.scan.spearman.r/p` | `test_spearman.py::ScanSpearmanTests` | تكافؤ الأعمدة وسلوك adjusted-only والميزانية. |
| `core.stats.confirm.bh` | `test_confirm.py` | الاختيار وعدم الاختيار، وحد تعدد المقارنات، واتفاق الإشارة، والتأثير الصفري، والمدخلات غير الصحيحة. |
| `core.stats.split.discovery/holdout` | `test_split.py` | اكتمال التقسيم وعدم التداخل والحتمية والمحاذاة للمصفوفات متساوية الطول والوسائط غير الصحيحة. |

## أعمال الاختبار التالية المحددة (لم تُجرَ أي تغييرات تشغيلية)

1. إضافة اختبارات رسم لـi32 للقسمة والباقي checked، والطرح والضرب checked، وكل عمليات wrapping؛ لا تستبدل اختبارات الدوال المساعدة اختبارات العمليات المسجلة.
2. إضافة جداول حقيقة منهجية لمقارنات i32 وعمليات bool and/or/not، وحالات true/false لـselect عبر أنواع القيم المدعومة.
3. إضافة اختبارات مقارنة وتحويل i64، بما فيها حدود التحويل الضيق والمقارنة مع المتصفح/المرجع حيثما كان الدعم قائمًا.
4. استكمال مقارنات f64 العددية واختبار مستقل على مستوى الرسم لـSpearman permutation.
5. إضافة اختبارات مباشرة لفواصل bootstrap للارتباط وفرق المتوسط، بمراجع حتمية وحالات إعادة سحب منحلّة.
6. تتبع `core.i32.trace` عبر التحقق من الآثار وتوزيع التنفيذ والإلغاء والفشل، ومساري تنفيذ Python.
7. تشغيل الاختبارات المركزة ومصفوفة CI كاملة بعد إضافة الاختبارات؛ هذا المستند يسجل الفحص ولا يدعي تشغيلها.

**يظل W0 مفتوحًا.** تسجل الخريطة الحالات غير المثبتة كفجوات للتحقق، لا كعيوب مؤكدة. لم يتغير أي سلوك تشغيلي في هذا التدقيق.
