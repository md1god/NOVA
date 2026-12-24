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
| `core.i32.div.checked` و`core.i32.rem.checked` | `test_core.py::RegisteredIntegerAndBooleanOperationTests::test_checked_sub_mul_div_and_remainder_as_graph_operations` | تنفيذ مباشر لعقد الرسم عبر منفّذي Python للقسمة باتجاه الصفر، وإشارة الباقي، والقسمة على صفر، وتجاوز نطاق MIN/-1 في القسمة، وحالة MIN%-1 = 0؛ ويظل اختبار الدوال المساعدة دليلًا إضافيًا. |
| `core.i32.sub.checked` و`core.i32.mul.checked` | `RegisteredIntegerAndBooleanOperationTests::test_checked_sub_mul_div_and_remainder_as_graph_operations` في `test_core.py` | حالات رسم مباشرة للنجاح وتجاوز النطاق عبر منفّذي Python المرجعي والمترجم. اختبار الرسوم العشوائية الـ400 دليل إضافي واسع، وليس ضمانًا لظهور كل عملية. |
| `core.i32.add.wrapping` و`sub.wrapping` و`mul.wrapping` | `RegisteredIntegerAndBooleanOperationTests::test_each_wrapping_graph_operation_at_signed_boundary`؛ ويختبر `WrappingSemanticsTests` أيضًا `wrap_i32` بمقارنته مع ctypes | لكل عملية مسجلة الآن حالة رسم مباشرة عند حد العدد الموقع عبر منفّذي Python، إضافة إلى اختبار الدالة المساعدة والاختبار التفاضلي العشوائي. |
| `core.i32.eq/ne/lt/le/gt/ge` | `RegisteredIntegerAndBooleanOperationTests::test_all_i32_comparisons_on_equal_and_signed_extremes` | اختبارات رسم حتمية مباشرة للمقارنات الست عند التساوي وحدود الأعداد الموقعة، عبر منفّذي Python. |
| `core.bool.and/or/not` | `RegisteredIntegerAndBooleanOperationTests::test_boolean_and_or_not_truth_tables_as_graph_operations` | اختبارات رسم مباشرة لجداول الحقيقة تغطي كل تركيبات المدخلات عبر منفّذي Python. |
| `core.bool.select` | `test_numeric.py::Validation::test_select_works_for_floats_and_arrays` و`RegisteredIntegerAndBooleanOperationTests::test_select_takes_each_branch_for_i32_and_bool` | اختبار مباشر لفرع false لمصفوفة، مع حالات رسم true/false لـi32 وbool عبر منفّذي Python. |
| `core.bool.assert` | `test_numeric.py::Scalars::test_assert` | سلوك النجاح والفشل المباشر مع تكافؤ منفّذي Python. |
| `core.i32.trace` | `test_effects.py::EffectTests`؛ و`test_effects.py::EffectHandlerFailureTests::test_handler_failure_aborts_without_rolling_back_prior_host_effects`؛ و`test_pybackend.py::GeneratedSourceTests::test_revocation_checked_per_effect` | توجد اختبارات مباشرة لترتيب الآثار والمنح في المفسّر، وللإلغاء في المنفّذ المترجم، ودليل عبر المنفّذين على انتقال استثناء متعامل المضيف مع بقاء الآثار السابقة ظاهرة دون تراجع. تظل حالات أخرى لمتعامل المضيف خارج هذا الاختبار. |

## عمليات i64 والتحويلات

| عائلة العمليات المسجلة | الأدلة التي تمت مراجعتها | التقييم / الفجوة المتبقية |
|---|---|---|
| `core.i64.add/sub/mul/div/rem.checked` | `test_i64.py::I64Tests::test_checked_boundaries` و`test_division_truncates_toward_zero` | حدود مختارة مباشرة، وقسمة على صفر، وتجاوز نطاق، وتكافؤ المرجعي والمترجم لحالات النجاح. ليست مصفوفة حسابية شاملة. |
| `core.i64.eq/ne/lt/le/gt/ge` | `test_i64.py::I64ComparisonAndCastTests::test_all_comparisons_at_equal_and_extreme_values` و`test_browser_i64.py::BrowserI64::test_comparisons_and_explicit_casts` | اختبارات رسم حتمية عبر Python المرجعي والمترجم عند التساوي والحدود الموقعة، بالإضافة إلى تحقق المتصفح من إيصالات المقارنات الست. |
| `core.i32.to_i64` و`core.i64.to_i32.checked` | `test_i64.py::I64ComparisonAndCastTests` يفحص توسيع i32 عند الحدود وتحويل i64 إلى i32 عند الحدود وحالات الرفض؛ و`test_browser_i64.py` يتحقق من إيصالات المتصفح للتحويلات الناجحة | اختبارات رسم مباشرة عبر منفّذي Python، بالإضافة إلى تحقق المتصفح من إيصالات التحويلات الحدية الناجحة. |
| i64 في المتصفح | `test_i64.py` يفحص تحقق المتصفح من الإيصال عند توفر Node؛ كما يظهر `test_browser_i64.py` في الجرد | التحقق من الإيصال وحده لا يثبت أن كل عمليات الحساب والمقارنة والتحويل لـi64 منفذة ومختبرة مستقلًا في المتصفح. |

## عمليات f64 العددية والمصفوفات

| عائلة العمليات المسجلة | الأدلة التي تمت مراجعتها | التقييم / الفجوة المتبقية |
|---|---|---|
| `core.f64.add/sub/mul/div` و`neg/abs/sqrt` و`eq/ne/lt/le/gt/ge` | `test_numeric.py::RegisteredNumericOperationCoverageTests::test_f64_subtraction_and_all_comparisons` مع الاختبارات العددية السابقة | توجد الآن حالات رسم حتمية للطرح والمقارنات الست عبر منفّذي Python؛ وتغطي الاختبارات السابقة عمليات حسابية وعمليات أحادية وأخطاء مختارة. |
| `core.i32.to_f64` | `test_arithmetic_and_compare` | تحويل مباشر من i32 إلى f64. |
| `core.f64a.len/get/append/min/max/dot` | `test_min_max_len_get_append_dot` و`test_array_errors` و`test_append_respects_array_limit` | نجاح تمثيلي، وأخطاء الشكل والفهرس، وحد append. |
| `core.f64a.sum/mean/var.sample/std.sample` | `test_sum_is_exact_and_order_independent` و`test_mean_var_std_against_exact_oracles` وحالات المقاييس القصوى و`test_numeric_properties.py` | أدلة مباشرة للمراجع والخواص والحدود؛ التباين والانحراف المعياري يستخدمان دلالة العينة. |
| `core.f64a.corr.pearson` | `test_pearson_against_exact_oracle_and_edge_cases` و`test_numeric_properties.py` | مرجع دقيق وحالات الانحلال والمقاييس المتطرفة. |
| `core.f64a.rank` و`core.f64a.corr.spearman` | `test_numeric.py::RegisteredNumericOperationCoverageTests::test_rank_spearman_and_standalone_spearman_permutation_graph_operations` و`test_spearman.py` | اختبار رسم مباشر لقيم الرتب وارتباط Spearman مع تكافؤ منفّذي Python. |
| المصفوفات عمومًا و`core.f64a.append` | `test_numeric.py` مع اختبارات الخواص | توجد فحوص مختارة لأحجام المدخلات والثوابت؛ يظل اتساق تطبيق الحدود عبر كل نقاط الدخول مفتوحًا. |

## عائلات العمليات الإحصائية

| عائلة العمليات المسجلة | الأدلة التي تمت مراجعتها | التقييم / الفجوة المتبقية |
|---|---|---|
| `core.stats.permutation_test.corr` | `test_numeric.py::PermutationTests` | مرجع مستقل ببذور، وحتمية، وسلوك الإشارة والفرض الصفري، وحدود عدد التبديلات والعمل. |
| `core.stats.permutation_test.mean_diff` | `PermutationTests::test_mean_diff` و`test_mean_based_resampling_uses_overflow_resistant_means` | مرجع دقيق لعينة صغيرة وأخطاء الحد الأدنى للعينة؛ يمكن توسيع تغطية الحدود. |
| `core.stats.permutation_test.spearman` | `test_numeric.py::RegisteredNumericOperationCoverageTests::test_rank_spearman_and_standalone_spearman_permutation_graph_operations` | اختبار رسم مباشر يقارن قيمة p لعملية Spearman المنفردة باختبار التبديل على الرتب المحسوبة صراحةً؛ ويُفحص منفّذا Python. |
| `core.stats.cohens_d` | `test_bootstrap.py::Effects` وحالة المقياس المتطرف في `test_numeric.py` | مرجع إحصائي مستقل، وحالات أخطاء، ومسارات مقاومة لتجاوز النطاق. |
| `core.stats.bootstrap_ci.mean` | `test_bootstrap.py` و`test_numeric.py` | الحتمية وترتيب المجال والتغطية التقريبية والتحقق من الوسائط ومتوسطات مقاومة للتجاوز. |
| `core.stats.bootstrap_ci.corr` و`mean_diff` | `test_bootstrap_effects.py::BootstrapEffects::test_corr_matches_independent_implementation` و`test_mean_diff_matches_independent_implementation`؛ و`test_numeric.py::RegisteredNumericOperationCoverageTests::test_bootstrap_correlation_and_mean_difference_graph_operations` | توجد مراجع مستقلة على مستوى الدوال المساعدة تستخدم SplitMix64 وإحصاءات مستقلة عند 300 إعادة سحب لكل عملية. وتغطي اختبارات الرسم المضافة بشكل منفصل توجيه العملية المسجلة والحتمية وشكل المجال المرتب وقيمه المحدودة وتكافؤ منفّذي Python. لم يُستدعَ المرجع المستقل من خلال عقدة الرسم نفسها بعد. |
| `core.stats.p_adjust.bonferroni/bh` | `test_numeric.py::PValues` و`test_adjusted.py` | أمثلة معروفة وخواص BH وقيم p غير الصحيحة وقبول/رفض انتقال adjusted-only. |
| `core.stats.scan.corr.r/p` | `test_scan.py` | تكافؤ الأعمدة، والأشكال غير الصحيحة، وميزانية العمل، وحماية هدف فارغ مع عدد أعمدة كبير. |
| `core.stats.scan.spearman.r/p` | `test_spearman.py::ScanSpearmanTests` | تكافؤ الأعمدة وسلوك adjusted-only والميزانية. |
| `core.stats.confirm.bh` | `test_confirm.py` | الاختيار وعدم الاختيار، وحد تعدد المقارنات، واتفاق الإشارة، والتأثير الصفري، والمدخلات غير الصحيحة. |
| `core.stats.split.discovery/holdout` | `test_split.py` | اكتمال التقسيم وعدم التداخل والحتمية والمحاذاة للمصفوفات متساوية الطول والوسائط غير الصحيحة. |



## التحقق عبر CI — لقطة الكود المختبرة

اكتمل workflow الاختبارات في GitHub Actions رقم **51681072647** بنجاح لنسخة الكود والاختبارات عند الالتزام `64ae25c39936dff849c5619df4d9a61fe204a237a`:

- Python 3.10 و3.12 و3.13: **نجاح 469/469 اختبارًا وحدويًا في كل إصدار**.
- مطابقة المفسّر: **129/129**.
- مطابقة منفّذ Python المترجم: **129/129**.
- مطابقة WASM: **93/129 حالة مدعومة**، مع **تخطي 36 حالة لعدم دعمها** و**صفر إخفاقات**. الحالات المتخطاة لا تُحسب نجاحًا.
- نجحت مهام مرجع f64 المستقل على Ubuntu x64 وARM64.
- تجربة قابلية إعادة الإنتاج: تطابقت الحالات 20/20، وأُعيد إنتاج الإيصالات 20/20، ورُفضت النتائج التي تم العبث بها 20/20.
- نجح التحقق من إيصالات المتصفح وفحوص أمثلة وسجلات الإيصالات في workflow.

كما اكتمل فحص صيانة وأمن وجودة المستودع رقم **51681073048** بنجاح، بما في ذلك التحقق من workflows وفحوص أمان Actions ومسح الاعتماديات والإعدادات وفحوص الجودة التي اكتشفها النظام.

تثبت هذه النتائج سلامة لقطة الكود المختبرة؛ أما التغييرات اللاحقة في هذا الطلب فهي توثيق فقط. ولا تثبت النتائج دعم WASM للعمليات غير المنفذة، أو اكتمال تغطية كل العمليات، أو وجود مرجع bootstrap مستقل، أو قبول المرحلة 0 بالكامل. يظل W0 مفتوحًا.

## التحقق المتبقي بعد هذه الإضافات

1. إضافة عدادات ظهور حتمية أو تأكيدات على توزيع العمليات المولدة لضمان التمرين المنهجي لكل عملية في مجموعة الرسوم العشوائية التفاضلية.
2. إضافة حالات تكافؤ مستهدفة للتنفيذات الأخرى فقط عندما تعلن تلك المنفّذات دعمها؛ لا تستنتج دعم WASM من تكافؤ Python.
3. تقوية التحقق من فواصل bootstrap بمراجع حساب مستقلة وحتمية، وبحالات صريحة لإعادة السحب المنحلة.
4. مراجعة الحالات المتبقية لمتعامل `core.i32.trace` بخلاف اختبار انتشار الاستثناء وعدم التراجع عن الآثار المنفذة؛ ومواصلة فحص حدود ومحاسبة العمليات العددية.
5. مواصلة مراجعة المصدر سطرًا بسطر وجرد كل الاختبارات والـfixtures؛ هذا التتبع لا يعني قبول المرحلة 0 بالكامل.

6. تشغيل الاختبارات المركزة ومصفوفة CI الكاملة لهذه الإضافات الاختبارية، وتسجيل النتائج الفعلية قبل إغلاق W0.

**يظل W0 مفتوحًا.** تسجل الخريطة الحالات غير المثبتة كفجوات للتحقق، لا كعيوب مؤكدة. وقد أُصلح في مراجعة المتابعة خلل مستقل في حساب ميزانية عمل فرق المتوسط عند اختلاف حجمي العينتين؛ ويُسجل في `FINDINGS.md`، وما زالت اختبارات الانحدار الخاصة به تنتظر CI على هذا الفرع.
