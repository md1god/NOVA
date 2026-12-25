# S2-5: Two-proportion power and MDE contract (partial runtime)

**Status:** Python interpreter and compiled-Python implementation slice; Browser/WASM unsupported.

## Operations

| Operation | Inputs | Result |
|---|---|---|
| `core.stats.power.two_proportion` | `control_probability:f64`, `treatment_probability:f64`, `sample_size:i32`, `simulations:i32`, `seed:i32`, `alpha:f64` | `f64` |
| `core.stats.mde.two_proportion` | `control_probability:f64`, `target_power:f64`, `sample_size:i32`, `simulations:i32`, `seed:i32`, `alpha:f64` | `f64` |

## Statistical model

- Two independent groups have equal fixed sample size (n).
- Outcomes are Bernoulli with control probability (p_0) and treatment probability (p_1).
- Each simulated 2×2 table is evaluated with the probability-ordering two-sided Fisher exact test already defined by NOVA. The exact rational p-value is compared directly with the exact rational value of the supplied binary64 alpha; it is not rounded to f64 for the rejection decision, so tiny positive p-values do not underflow into a false zero.
- Estimated power is (	ext{rejections}/B), where (B) is the number of simulations and rejection means exact p-value (leq alpha).
- Degenerate margins are assigned p=1 because they contain no evidence against the null.
- This is a Monte Carlo estimate. It does not include a Monte Carlo confidence interval and does not guarantee the power of a future study.

## Reproducibility

- The random stream is SplitMix64 with the supplied signed i32 seed reduced modulo (2^{64}).
- Each Bernoulli draw compares the upper 53 bits of the next random word with (lfloor p,2^{53}floor). This exact discretization is part of version 1.
- The same seed reproduces the same simulation.
- MDE searches only for a positive increase (p_1-p_0), not a decrease or a two-sided absolute change.
- MDE uses 24 bisection steps on ([0,1-p_0]), resetting the same seed for every candidate (common random numbers). Resolution is ((1-p_0)/2^{24}). It returns the upper endpoint whose estimated power meets the target; this is a simulation-based estimate, not a mathematical guarantee that the true power meets the target.
- If even (p_1=1) fails to reach the requested estimated power, MDE fails closed rather than returning a fabricated value.

## Input and resource limits

- Probabilities and alpha are finite and in their stated ranges; (0<alpha<1).
- `sample_size` is an integer in [2, 1000].
- `simulations` is in [1, `Limits.max_permutations`].
- Power work is conservatively budgeted as (2Bn); MDE reserves (24cdot2Bn) before beginning. The shared limit is `Limits.max_permutation_work`.
- Browser and WASM do not implement these operations and must reject them as unsupported; they must not silently substitute an approximation.

## Verification

`tools/power_reference_oracle.py` independently implements SplitMix64, Bernoulli generation, and the exact probability-ordering Fisher test using only the Python standard library and exact fractions. `tests/test_s2_5_power.py` compares seeded power and MDE against that oracle, exercises both Python execution paths, and covers invalid inputs and work exhaustion.

## العربية

**الحالة:** تنفيذ جزئي في المفسّر وواجهة Python المترجمة؛ المتصفح وWASM لا يدعمان العمليتين.

تعمل العمليتان على مجموعتين مستقلتين متساويتين في الحجم، ونتائج برنولي باحتمالي نجاح (p_0) و(p_1). تُقيّم كل محاكاة باختبار Fisher الدقيق ثنائي الطرف وفق ترتيب الاحتمالات، وتُقارن قيمة p الكسرية الدقيقة بقيمة alpha الثنائية الدقيقة دون تقريب وسيط إلى f64، لتجنب فقد القيم الصغيرة بسبب underflow. القدرة المقدرة هي عدد حالات الرفض مقسومًا على عدد المحاكاة؛ وليست مجال ثقة ولا ضمانًا لقوة دراسة مستقبلية.

يستخدم التنفيذ SplitMix64 بالبذرة المحددة، ويحوّل كل احتمال إلى عتبة صحيحة (lfloor p,2^{53}floor) تقارن بأعلى 53 بت من الكلمة العشوائية. يبحث MDE عن زيادة موجبة فقط فوق نسبة الأساس عبر 24 خطوة بحث ثنائي مع إعادة استخدام تدفق البذرة نفسه. دقته ((1-p_0)/2^{24})، والنتيجة تقدير محاكاة وليست ضمانًا رياضيًا.

حجم كل مجموعة بين 2 و1000، وعدد المحاكاة وحد العمل مقيدان بـ`Limits`. تُحسب ميزانية القدرة على أساس 3Bn لتشمل توليد العينات وتقييم دعم اختبار Fisher؛ ويحجز MDE ميزانية 25 ضعف ذلك قبل البدء (فحص إمكانية بلوغ الهدف ثم 24 تقييمًا للبحث الثنائي). إذا لم تبلغ المحاكاة حتى عند (p_1=1) القوة المستهدفة، يفشل التنفيذ بوضوح. يجب على المتصفح وWASM رفض العمليتين باعتبارهما غير مدعومتين إلى أن ينفذ عقدهما ويُختبر.
