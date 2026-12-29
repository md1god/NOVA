# S2-5: Two-proportion power and MDE contract (partial runtime)

**Status:** Python interpreter, compiled-Python, and browser verifier implementation slice; WASM unsupported.

## Operations

| Operation | Inputs | Result |
|---|---|---|
| `core.stats.power.two_proportion` | `control_probability:f64`, `treatment_probability:f64`, `sample_size:i32`, `simulations:i32`, `seed:i32`, `alpha:f64` | `f64` |
| `core.stats.mde.two_proportion` | `control_probability:f64`, `target_power:f64`, `sample_size:i32`, `simulations:i32`, `seed:i32`, `alpha:f64` | `f64` |

## Statistical model

- Two independent groups have equal fixed sample size n.
- Outcomes are Bernoulli with control probability p0 and treatment probability p1.
- Each simulated 2x2 table is evaluated with NOVA's probability-ordering two-sided Fisher exact test.
- The exact rational p-value is compared directly with the exact rational value of the supplied binary64 alpha. It is not rounded to f64 for the rejection decision, so tiny positive p-values cannot underflow into a false zero.
- Estimated power is rejections divided by B, where B is the number of simulations and rejection means exact p-value <= alpha.
- Degenerate margins are assigned p=1 because they contain no evidence against the null.
- This is a Monte Carlo estimate. It does not include a Monte Carlo confidence interval and does not guarantee the power of a future study.

## Reproducibility

- The random stream is SplitMix64 with the supplied signed i32 seed reduced modulo 2^64.
- Each Bernoulli draw compares the upper 53 bits of the next random word with floor(p * 2^53). This exact discretization is part of version 1.
- The same seed reproduces the same simulation.
- MDE searches only for a positive increase p1-p0, not a decrease or a two-sided absolute change.
- MDE uses 24 bisection steps on [0, 1-p0], resetting the same seed for every candidate (common random numbers). Resolution is (1-p0)/2^24.
- MDE first tests attainability at p1=1, then performs 24 bisection evaluations. It reserves work for all 25 simulations in advance. It returns the upper endpoint whose estimated power meets the target while the immediately lower bisection endpoint does not. The search assumes power increases monotonically with the positive treatment probability; finite Monte Carlo noise can violate that assumption, so this is a simulation-based estimate, not a global-minimum proof or a guarantee that true power meets the target.
- If even p1=1 fails to reach the requested estimated power, MDE fails closed rather than returning a fabricated value.

## Input and resource limits

- Probabilities are finite and in [0, 1]; control probability for MDE is in [0, 1); target power is in (0, 1); alpha is in (0, 1).
- sample_size is an integer in [2, 1000].
- simulations is in [1, Limits.max_permutations].
- Power work is conservatively budgeted as 3 * B * n to cover sampling and exact-test support evaluation.
- MDE reserves 25 * 3 * B * n before beginning. The shared limit is Limits.max_permutation_work.
- The browser verifier enforces the same input checks and default Limits, replays the exact SplitMix64 stream, exact rational Fisher decision, and 24-step bisection, and reports `unsupported` when the reserved simulation work exceeds its 5,000,000-unit browser replay budget (it never substitutes an approximation). WASM does not implement these operations and must reject them as unsupported.

## Verification

tools/power_reference_oracle.py independently implements SplitMix64, Bernoulli generation, and the exact probability-ordering Fisher test using only the Python standard library and exact fractions. tests/test_s2_5_power.py compares seeded power and MDE against that oracle, exercises both Python execution paths, and covers invalid inputs and work exhaustion. tests/test_browser_verifier.py and tests/test_conformance_agreement.py compare browser replay with Python receipts on seeded and edge-grid power/MDE cases, check invalid-input rejection, and check the browser replay cap.

## العربية

**الحالة:** تنفيذ جزئي في المفسّر وواجهة Python المترجمة ومتحقق المتصفح؛ WASM لا يدعم العمليتين.

تعمل العمليتان على مجموعتين مستقلتين متساويتين في الحجم، ونتائج برنولي باحتمالي نجاح p0 وp1. تُقيّم كل محاكاة باختبار Fisher الدقيق ثنائي الطرف وفق ترتيب الاحتمالات. تُقارن قيمة p الكسرية الدقيقة بقيمة alpha الثنائية الدقيقة دون تقريب وسيط إلى f64، لتجنب فقد القيم الصغيرة بسبب underflow. القدرة المقدرة هي نسبة حالات الرفض إلى عدد المحاكاة؛ وليست مجال ثقة ولا ضمانًا لقوة دراسة مستقبلية.

يستخدم التنفيذ SplitMix64 بالبذرة المحددة، ويحوّل كل احتمال إلى عتبة صحيحة floor(p * 2^53) تقارن بأعلى 53 بت من الكلمة العشوائية. يبحث MDE عن زيادة موجبة فقط فوق نسبة الأساس عبر 24 خطوة بحث ثنائي مع إعادة استخدام تدفق البذرة نفسه، ويفترض ازدياد القدرة المقدرة مع احتمال المعالجة. قد تكسر ضوضاء مونت كارلو هذا الافتراض في بعض العينات. دقته (1-p0)/2^24. يختبر أولًا إمكانية بلوغ الهدف عند p1=1، ثم ينفذ 24 تقييمًا؛ لذلك يحجز ميزانية 25 تشغيلًا كاملًا قبل البدء.

حجم كل مجموعة بين 2 و1000، وعدد المحاكاة وحد العمل مقيدان بـLimits. تُحسب ميزانية القدرة على أساس 3*B*n لتشمل توليد العينات وتقييم دعم اختبار Fisher؛ ويحجز MDE ميزانية 25 ضعف ذلك قبل البدء. إذا لم تبلغ المحاكاة حتى عند p1=1 القوة المستهدفة، يفشل التنفيذ بوضوح. يفرض متحقق المتصفح فحوص المدخلات وحدود Limits الافتراضية نفسها، ويعيد تدفق SplitMix64 الدقيق وقرار Fisher الكسري الدقيق والبحث الثنائي في 24 خطوة، ويبلّغ unsupported إذا تجاوز العمل المحجوز ميزانية إعادة التشغيل في المتصفح البالغة 5,000,000 وحدة. لا ينفذ WASM العمليتين ويجب أن يرفضهما باعتبارهما غير مدعومتين.
