# NOVA
### Native Objective Virtual Architecture

**English · العربية** — each section is followed by its Arabic version. Results log: [FINDINGS.md](FINDINGS.md)

NOVA is an experimental architecture project exploring a clearer execution contract between programs and computers.

It is not simply another general-purpose language with different syntax. NOVA investigates a typed execution graph whose operations have explicit inputs, outputs, dependencies, effects, and authority requirements. The long-term goal is to make programs easier to inspect, validate, schedule, and lower to different hardware targets.

> **Status: experimental v0.1 prototype.** This repository contains a Python JSON-graph validator and reference interpreter for a small integer/boolean subset. NOVA is not yet a production compiler, secure sandbox, native processor, formal proof system, or demonstrated performance improvement.

<div dir="rtl" lang="ar">

NOVA مشروع معماري تجريبي يبحث عن عقد تنفيذ أوضح وأكثر صراحة بين البرامج وأجهزة الكمبيوتر.

المشروع ليس مجرد لغة برمجة عامة جديدة بقواعد كتابة مختلفة. نحن ندرس تمثيل البرنامج كرسم بياني من العمليات ذات الأنواع المحددة، بحيث تكون مدخلات كل عملية ومخرجاتها واعتمادياتها وآثارها ومتطلبات صلاحياتها واضحة. الهدف طويل المدى هو جعل البرامج أسهل في الفحص والتحقق والجدولة والتحويل إلى أهداف عتادية مختلفة.

> **الحالة: نموذج أولي تجريبي v0.1.** يحتوي المستودع حاليًا على مدقّق ومفسّر مرجعي بلغة Python لتمثيل بياني بصيغة JSON، ويدعم مجموعة صغيرة من عمليات الأعداد الصحيحة والقيم المنطقية، وشريحة أولى من «مسار العلوم»: أعداد `f64` ومصفوفات `f64[]` وإحصاء واختبارات تبديل بمولّد عشوائي محدد وتصحيح المقارنات المتعددة (انظر Track S في [خارطة الطريق](docs/roadmap.md)). NOVA ليست بعد مترجمًا إنتاجيًا أو بيئة عزل آمنة أو معالجًا أصليًا أو نظام إثبات رسمي، ولم يثبت أنها تحقق تحسنًا في الأداء.

</div>

## The idea

~~~text
Human intent / AI-assisted authoring
                |
                v
        NOVA Text (v0.1 subset)
                |
          parser (v0.1 subset)
                |
                v
        NOVA Core Graph
                |
      validation + type checks
                |
                v
        reference runtime
                |
       future compiler backends
          /      |      \
        CPU     GPU   other devices
~~~

NOVA changes the **program-to-machine contract**. Instead of treating a program only as a sequence of low-level instructions, a program is represented as a graph of typed operations and explicit dependencies. This can make data relationships inspectable, expose independent work, and provide a defined place to validate effects and capabilities.

The physical hardware still executes its own machine instructions. NOVA does not claim that current CPUs directly execute arbitrary human intent or that a new processor is already implemented. The first target is a precise software representation and runtime that can eventually lower to existing hardware.

<div dir="rtl" lang="ar">

**الفكرة**

~~~text
نية الإنسان / تأليف بمساعدة الذكاء الاصطناعي
                    |
                    v
             NOVA Text (مجموعة v0.1 فرعية)
                    |
             محلّل نصوص (لاحقًا)
                    |
                    v
              NOVA Core Graph
                    |
             التحقق وفحص الأنواع
                    |
                    v
              المفسّر المرجعي
                    |
            واجهات ترجمة مستقبلية
               /      |      \
             CPU     GPU   أجهزة أخرى
~~~

تسعى NOVA إلى تغيير **العقد بين البرنامج والآلة**. فبدلًا من النظر إلى البرنامج باعتباره سلسلة طويلة من التعليمات منخفضة المستوى فقط، نمثّله كرسم بياني من عمليات ذات أنواع واعتماديات صريحة. هذا التمثيل قد يجعل علاقات البيانات قابلة للفحص، ويكشف العمليات المستقلة، ويوفر مكانًا واضحًا للتحقق من الآثار والصلاحيات.

تظل الأجهزة الفعلية تنفّذ تعليماتها الثنائية الخاصة بها. لا تدّعي NOVA أن المعالجات الحالية تنفّذ نية الإنسان مباشرة، ولا أن لدينا معالجًا جديدًا جاهزًا. البداية هي بناء تمثيل برمجي دقيق ومفسّر مرجعي يمكن لاحقًا ربطه بالأجهزة الموجودة.

</div>

## Why explore NOVA?

1. **Operations with defined meaning:** every operation has a stable identity, version, typed contract, and specified failure behavior.
2. **Explicit dataflow:** inputs, outputs, and dependencies are represented directly rather than inferred from hidden execution order.
3. **Declared effects and authority:** memory, I/O, device access, and other side effects should be visible and capability-controlled.
4. **Parallelism from dependencies:** independent operations may be scheduled concurrently when their effects permit it.
5. **Portable semantics:** different backends should preserve the same defined behavior or reject unsupported operations.

These are design goals, not proven advantages. Claims about speed, compactness, safety, or productivity require tests and reproducible comparisons.

<div dir="rtl" lang="ar">

**لماذا نبحث في NOVA؟**

1. **عمليات ذات معنى محدد:** لكل عملية هوية وإصدار وعقد أنواع وسلوك أخطاء موصوف.
2. **تدفق بيانات صريح:** تظهر المدخلات والمخرجات والاعتماديات مباشرة، بدل استنتاجها من ترتيب تنفيذ خفي.
3. **إعلان الآثار والصلاحيات:** يجب أن تكون تغييرات الذاكرة وعمليات الإدخال والإخراج والوصول للأجهزة ظاهرة وخاضعة للصلاحيات.
4. **استخراج التوازي من الاعتماديات:** يمكن جدولة العمليات المستقلة بالتوازي عندما تسمح آثارها بذلك.
5. **دلالة قابلة للنقل:** ينبغي أن تحافظ واجهات التنفيذ المختلفة على السلوك المحدد نفسه، أو ترفض العمليات التي لا تدعمها.

هذه أهداف بحث وتصميم وليست مزايا مثبتة. لا بد أن تثبت NOVA أي ادعاء يتعلق بالسرعة أو الاختصار أو الأمان أو الإنتاجية من خلال الاختبارات والمقارنات القابلة لإعادة التنفيذ.

</div>

## What NOVA is — and is not

| NOVA is | NOVA is not |
|---|---|
| An experimental execution architecture and intermediate representation | A finished replacement for Python, Rust, C++, or processor ISAs |
| A typed graph of versioned operations | Plain English executed directly by a CPU |
| Designed for AI-assisted authoring and deterministic validation | A prompt template or LLM-only framework |
| Intended to target existing hardware first | A claim that binary machine code is no longer needed |
| A research path toward possible specialized hardware | A guarantee of universal speed, safety, or zero defects |

<div dir="rtl" lang="ar">

**ما هي NOVA وما الذي ليست عليه؟**

| NOVA هي | NOVA ليست |
|---|---|
| معمارية تنفيذ وتمثيل وسيط تجريبي | بديلًا مكتملًا عن Python أو Rust أو C++ أو معمارية المعالجات |
| رسمًا بيانيًا typed لعمليات ذات إصدارات | لغة طبيعية ينفذها المعالج مباشرة |
| مصممة لدعم التأليف بمساعدة الذكاء الاصطناعي والتحقق الحتمي | قالب أوامر أو إطارًا يعتمد على نماذج اللغة فقط |
| تستهدف الأجهزة الحالية أولًا | ادعاءً بأننا لم نعد نحتاج إلى التعليمات الثنائية |
| مسارًا بحثيًا لاحتمال تطوير عتاد متخصص | ضمانًا للسرعة الشاملة أو الأمان الكامل أو انعدام الأخطاء |

</div>

## Architecture layers

- **NOVA Text:** readable authoring and review syntax. A small line-oriented v0.1 subset is implemented in `src/nova/text.py` and lowers to Core Graph JSON; see [examples/add.nova](examples/add.nova). It has no capability or effect syntax yet.
- **NOVA Core Graph:** versioned JSON interchange graph of operations, typed values, and dependencies.
- **Validator:** checks graph structure, operation identity/version, exact input names, types, value references, constants, and dependency cycles.
- **Reference interpreter:** executes constants, checked i32 arithmetic (including truncating division and remainder), i32 comparisons, and boolean selection.
- **Effects and capabilities (first slice):** graphs declare capabilities (`capability log: Trace.Write`) and bind effectful nodes with `using log`. The validator checks declarations, authority match, and that conflicting effects are ordered by a dependency chain; the interpreter fails closed unless the environment grants a matching, unrevoked `Capability`, re-checked at each effect. Only one effect (`trace.write`) exists.
- **Backends:** an experimental Python-source backend (`src/nova/pybackend.py`) lowers validated graphs to straight-line Python for differential testing; lowering to native CPU/GPU toolchains is future work.

See [Architecture](docs/architecture.md) and the [v0.1 draft specification](spec/NOVA-IR-v0.1.md).

<div dir="rtl" lang="ar">

**طبقات المعمارية**

- **NOVA Text:** صيغة مقروءة للتأليف والمراجعة. يوجد محلّل لمجموعة فرعية صغيرة في `src/nova/text.py` يحوّلها إلى Core Graph JSON؛ انظر [examples/add.nova](examples/add.nova). لا توجد بعد صيغة للصلاحيات أو الآثار.
- **NOVA Core Graph:** رسم بياني وسيط بصيغة JSON، ذي إصدار، يصف العمليات والقيم ذات الأنواع والاعتماديات.
- **المدقّق:** يتحقق النموذج الأولي من بنية الرسم، وهوية العملية وإصدارها، وأسماء المدخلات الدقيقة، والأنواع، ومراجع القيم، والثوابت، ودورات الاعتماديات.
- **المفسّر المرجعي:** ينفّذ الثوابت والحسابات الصحيحة checked i32 والمقارنات i32 والاختيار المنطقي المدعوم حاليًا.
- **الآثار والصلاحيات (شريحة أولى):** يعلن الرسم صلاحيات (`capability log: Trace.Write`) ويربط العقد ذات الأثر بها عبر `using log`. يتحقق المدقّق من الإعلانات وتطابق السلطة وترتيب الآثار المتعارضة بسلسلة اعتماد، ويفشل المفسّر مغلقًا ما لم تمنح البيئة صلاحية مطابقة وغير ملغاة، ويعيد فحصها عند كل أثر. يوجد أثر واحد فقط (`trace.write`).
- **واجهات الترجمة:** تحويل مستقبلي إلى أدوات بناء CPU وGPU الموجودة.

اقرأ [وثيقة المعمارية](docs/architecture.md) و[مسودة مواصفات v0.1](spec/NOVA-IR-v0.1.md).

</div>

## Experimental integration with Explorer

A bridge in [Explorer](https://github.com/md1god/MDM1.org/tree/main/Explorer) archives multi-model discovery runs, acoustic measurements, hypotheses, and provenance in portable project records.

- The archive formats `NOVA-OBS/0.1` and `NOVA-OBS-ARCHIVE/0.1` are separate from the executable NOVA Core Graph.
- The bridge preserves raw observations, measurements, hypotheses, provenance, and limitations; it does not assign universal meanings to numbers or signals.
- This does not mean the current NOVA interpreter can execute or understand sensor streams, nor that Explorer translates bird, plant, or inanimate communication.
- A NOVA-side archive reader is not implemented yet. See the [integration contract](docs/explorer-integration.md).

This creates a reproducible data-gathering path for future experiments. It does not claim to abolish mathematics, physical data encoding, or to prove a new communication language.

<div dir="rtl" lang="ar">

**التكامل التجريبي مع مستكشف Explorer**

يوجد جسر تجريبي في مشروع [مستكشف Explorer](https://github.com/md1god/MDM1.org/tree/main/Explorer) يحفظ تشغيلات الاكتشاف متعدد النماذج وقياسات الصوت والفرضيات في أرشيف مشروع قابل للتصدير.

- صيغة الأرشيف منفصلة عن رسم التنفيذ: `NOVA-OBS/0.1` و`NOVA-OBS-ARCHIVE/0.1`.
- الجسر يحفظ البيانات الخام والقياسات والفرضيات ومصدرها وحدودها؛ ولا يضع معنى عالمياً للأرقام أو الإشارات.
- هذا التكامل لا يعني أن مفسّر NOVA الحالي ينفّذ الإشارات أو يفهمها، ولا أن مستكشف يترجم لغة الطيور أو النبات أو الجماد.
- قارئ الأرشيف داخل NOVA لم يُنفذ بعد؛ التفاصيل والقيود في [وثيقة التكامل](docs/explorer-integration.md).

هذا مسار لجمع بيانات قابلة لإعادة الفحص وبناء تجارب لاحقة، وليس ادعاءً بإلغاء الرياضيات أو الترميز الفيزيائي أو إثبات لغة تواصل جديدة.

</div>

## Run the reference prototype

Requires Python 3.10 or newer.

~~~bash
python -m pip install -e .
nova examples/add.json
nova examples/add.nova   # NOVA Text, same result
nova examples/trace.nova --allow-trace   # effect + capability demo
nova examples/inputs.nova --input x=40 --input y=2   # graph inputs
python -m unittest discover -s tests -v
~~~

The example computes 19 + 23 and returns:

~~~json
{
  "answer": 42
}
~~~

The current interpreter supports: core.const, core.i32.add.checked, core.i32.sub.checked, core.i32.mul.checked, core.i32.add/sub/mul.wrapping (two's-complement wrap, never fail), core.i32.div.checked, core.i32.rem.checked (truncating; zero divisor and INT_MIN / -1 are errors), core.i32.eq/ne/lt/le/gt/ge, core.bool.and/or/not, core.bool.select, core.input (caller-supplied i32 or bool), the effectful core.i32.trace (requires a granted Trace.Write capability), and the Track S numeric operations on `f64`/`f64[]` (arithmetic, array statistics, Pearson correlation, seeded permutation tests, bootstrap, Cohen's d, p-value adjustment, `core.bool.assert`; see spec sections 14 and 17). See the [support matrix](docs/support-matrix.md) for what each runtime accepts.

The file [sketches/racing.nova](sketches/racing.nova) is a **design sketch, not executable NOVA Text**. The parser rejects it (it uses `capability` declarations and operations that do not exist in v0.1).

<div dir="rtl" lang="ar">

**تشغيل النموذج الأولي**

يتطلب Python 3.10 أو أحدث.

~~~bash
python -m pip install -e .
nova examples/add.json
nova examples/add.nova   # NOVA Text، النتيجة نفسها
nova examples/trace.nova --allow-trace   # مثال الآثار والصلاحيات
nova examples/inputs.nova --input x=40 --input y=2   # مدخلات الرسم
python -m unittest discover -s tests -v
~~~

المثال يحسب 19 + 23 ويعيد:

~~~json
{
  "answer": 42
}
~~~

العمليات المدعومة حاليًا هي: core.const وcore.i32.add.checked وcore.i32.sub.checked وcore.i32.mul.checked وcore.i32.div.checked وcore.i32.rem.checked (قسمة وباقٍ بالتقريب نحو الصفر؛ المقسوم عليه صفر وINT_MIN / -1 خطآن) وcore.i32.add/sub/mul.wrapping (التفاف المتمم الثنائي، لا تفشل أبدًا) وcore.i32.eq/ne/lt/le/gt/ge وcore.bool.and/or/not وcore.bool.select وcore.input (مدخل i32 أو bool أو f64 أو f64[] يقدّمه المستدعي) وcore.i32.trace ذات الأثر (تتطلب صلاحية Trace.Write ممنوحة)، وعمليات المسار S العددية على `f64`/`f64[]` (حساب وإحصاء المصفوفات وارتباط بيرسون واختبارات التبديل بالبذرة وbootstrap وCohen's d وتصحيح p وcore.bool.assert؛ انظر قسمي المواصفة 14 و17). وانظر [مصفوفة الدعم](docs/support-matrix.md) لمعرفة ما يقبله كل منفّذ.

الملف [sketches/racing.nova](sketches/racing.nova) **رسم توضيحي للتصميم وليس كود NOVA Text قابلًا للتنفيذ**. المحلّل يرفضه لأنه يستخدم `capability` وعمليات غير موجودة في v0.1.

</div>

## Browser verifier (no server)

`web/index.html` verifies receipts entirely in the browser: open it from any static host (or `python -m http.server` in `web/`), paste a receipt or choose a file, and it re-executes the program with `web/nova-verify.mjs` (dependency-free; SHA-256 via Web Crypto). The same module can be imported by Explorer: `import { verifyReceiptText } from "./nova-verify.mjs"` returns `{status: "verified" | "failed" | "unsupported", problems}`.

It supports i32/bool programs only; floats, `i64`, arrays, capabilities and effects are reported as `unsupported`, never as verified. CI cross-checks it against receipts produced by the Python implementation (valid, tampered and forged). "Verified" means reproducible, not authentic.

The earlier loopback HTTP bridge (`nova-serve`) has been removed; nothing needs a local server or token any more.

<div dir="rtl" lang="ar">

**متحقق المتصفح (بدون خادم)**

الملف `web/index.html` يتحقق من إيصالات التنفيذ داخل المتصفح فقط: الصق الإيصال أو اختر ملفًا فتُعاد تنفيذه محليًا بواسطة `web/nova-verify.mjs` (بلا اعتماديات، وSHA-256 عبر Web Crypto). لا يُرفع شيء ولا يلزم خادم أو رمز سري. يدعم برامج i32 وbool فقط، وما عداها يُعرض "غير مدعوم" ولا يُعرض أبدًا "متحقَّق". "متحقَّق" تعني قابلية إعادة الإنتاج، لا صحة نسبة الإيصال إلى كاتبه. وقد أُزيل الجسر المحلي `nova-serve`.

</div>

## Validation and tests

The test suite covers arithmetic, dependency ordering, unknown operations, type mismatches, cycles, overflow, exact operation input names, unexpected attributes, integer constant ranges, duplicate graph names, and invalid JSON module roots.

Validation establishes conformance to implemented rules. It does not prove that a program achieves its real-world goal, is secure against every attack, or is free of bugs.

<div dir="rtl" lang="ar">

تُشغَّل الاختبارات بالأمر `python -m unittest discover -s tests`. وتغطي المدقّق والمفسّر والـbackend والإيصالات والعقود والأعداد العلمية، إضافة إلى مجموعة المطابقة.

</div>

## Resource limits

`validate_module`, `execute_module`, and `compile_graph` enforce `nova.Limits` before any expensive work: at most 64 graphs, 100,000 nodes per graph, 250,000 nodes in total, 256-character identifiers, and 64 capabilities per graph (override by passing your own `Limits`). The CLI and parser report an oversized integer literal as a normal error. These limits bound validation cost for hostile input; they are not a CPU-time or memory sandbox for execution.

**Execution budget.** Separately from validation `Limits`, the reference interpreter accepts a `Budget` (`max_steps` for executed nodes, `max_work` for estimated work units: one per node, plus array elements, plus permutations × sample size). Exceeding it aborts the run with an error; no partial result is reported. CLI: `--max-steps N`, `--max-work N` (interpreter only; the Python backend and browser verifier do not enforce it; a memory budget is still planned).

<div dir="rtl" lang="ar">

**حدود الموارد**

تفرض `validate_module` و`execute_module` و`compile_graph` الكائن `nova.Limits` قبل أي عمل مكلف: 64 رسمًا كحد أقصى، و100,000 عقدة لكل رسم، و250,000 عقدة إجمالًا، ومعرّفات بطول 256 حرفًا، و64 صلاحية لكل رسم (يمكن تمرير `Limits` خاص). ويُبلغ الـCLI والمحلّل عن العدد الصحيح الضخم كخطأ عادي. هذه الحدود تقيّد كلفة التحقق من مدخلات عدائية، وليست sandbox لوقت المعالج أو الذاكرة أثناء التنفيذ.

وإضافةً إلى ذلك توجد **ميزانية تنفيذ** منفصلة (`Budget`): حدّ لعدد العقد المنفَّذة وحدّ لوحدات عمل تقديرية (عقدة = وحدة، وعناصر المصفوفات، وعدد التبديلات × حجم العيّنة). عند تجاوزها يتوقف التشغيل بخطأ ولا تُعرض نتيجة. تُفعَّل بـ`--max-steps` و`--max-work`، وهي للمفسّر المرجعي فقط (الـbackend ومتحقق المتصفح لا يطبّقانها)، وميزانية الذاكرة ما زالت مخططة.

</div>

## Experimental Python backend

`nova examples/add.nova --backend python` runs the same graph through generated Python; `--emit-python` prints the generated source. It exists to prove that a second implementation can pass the conformance suite and agree with the reference interpreter on 400 seeded random graphs (including overflow errors). It is **not** a native backend, makes no performance claim, and is not a sandbox: the generated code is built only from validated graphs and executed without builtins, but that is defence in depth, not a security boundary.

<div dir="rtl" lang="ar">

**backend تجريبي بلغة Python**

الأمر `nova examples/add.nova --backend python` ينفّذ الرسم نفسه عبر شيفرة Python مولّدة، و`--emit-python` يطبع الشيفرة المولّدة. الهدف إثبات أن تنفيذًا ثانيًا يمرّ بمجموعة المطابقة ويتفق مع المفسّر المرجعي على 400 رسم عشوائي ثابت البذرة (بما فيها أخطاء overflow). هذا **ليس** backend أصليًا، ولا يدّعي أي أداء، وليس sandbox: الشيفرة المولّدة تُبنى من رسوم تم التحقق منها فقط وتُنفّذ بلا builtins، لكن ذلك دفاع إضافي وليس حدًا أمنيًا.

</div>

## Benchmarks

`python benchmarks/bench.py` compares the interpreter, the Python backend, and hand-written Python on synthetic graphs, with warm-up, repeated samples, and environment disclosure. One sandbox run is recorded in [benchmarks/RESULTS.md](benchmarks/RESULTS.md) with its caveats. These are not native-code measurements and show no advantage over native toolchains.

<div dir="rtl" lang="ar">

**القياسات**

يقارن `python benchmarks/bench.py` بين المفسّر وbackend الـPython وشيفرة Python مكتوبة يدويًا على رسوم اصطناعية، مع تسخين وعينات متكررة وإفصاح عن البيئة. سُجّل تشغيل واحد في بيئة معزولة (sandbox) في [benchmarks/RESULTS.md](benchmarks/RESULTS.md) مع تحفظاته. هذه ليست قياسات لشيفرة أصلية ولا تُظهر أي أفضلية على سلاسل الأدوات الأصلية.

</div>

## Conformance suite

Run it from the command line with `nova-conformance conformance` (or `python -m nova.conformance conformance --backend python`); it prints failures only (`-v` lists every case) and exits 1 on any non-conformance, 2 if fixtures cannot be loaded. For debugging, `nova FILE --trace-nodes` prints every executed node's value to stderr (interpreter only).

`conformance/` holds data-driven fixtures: `valid/NAME.nova` with `NAME.expected.json` (expected outputs, optional trace, grants, and inputs) and `invalid/NAME.nova` with an `# expect-error:` header. `nova.conformance.run_case(case, execute)` accepts any executor with the signature `execute(module, graph_name, capabilities, inputs)`, so a future backend can be checked against the same cases as the reference interpreter. The corpus is an initial set; passing it does not establish full conformance with the draft specification.

<div dir="rtl" lang="ar">

**مجموعة اختبارات المطابقة**

شغّلها من سطر الأوامر بـ`nova-conformance conformance` (أو `python -m nova.conformance conformance --backend python`)؛ تطبع الإخفاقات فقط (و`-v` يعرض كل الحالات) وتنتهي بالرمز 1 عند أي عدم مطابقة، و2 إذا تعذّر تحميل الحالات. وللتنقيح يطبع `nova FILE --trace-nodes` قيمة كل عقدة منفّذة إلى stderr (للمفسّر فقط).

يحتوي `conformance/` على حالات مبنية على بيانات: `valid/NAME.nova` مع `NAME.expected.json` (المخرجات المتوقعة، وقد يضم التتبع والصلاحيات الممنوحة)، و`invalid/NAME.nova` مع سطر `# expect-error:`. تقبل `nova.conformance.run_case(case, execute)` أي منفّذ بالتوقيع `execute(module, graph_name, capabilities, inputs)`، فيمكن فحص أي backend لاحق بالحالات نفسها التي يُفحص بها المفسّر المرجعي. المجموعة أولية، ونجاحها لا يثبت المطابقة الكاملة للمواصفة المسودة.

</div>

## Scientific numerics and discovery (Track S)

NOVA has `f64` and `f64[]` (IEEE binary64, finite values only: NaN, infinity, division by zero and negative square roots are errors), and operations for statistics: sums with `math.fsum`, mean, variance, Pearson correlation, Cohen's d, seeded permutation tests, percentile bootstrap intervals, Bonferroni and Benjamini–Hochberg adjustment. Randomness is a fixed SplitMix64 stream, so a seed gives the same answer on every backend.

For exploratory work the protocol is part of the language rather than an outside script: `core.stats.split.discovery` and `core.stats.split.holdout` partition data by seed (equal-length arrays are split alike), and `core.stats.confirm.bh` selects candidates on the discovery half (Benjamini–Hochberg) and confirms them on the holdout half (Bonferroni over the selection, same effect sign). `core.stats.scan.corr.r` and `core.stats.scan.corr.p` test a whole family of candidate columns against a target in one operation (the column count is an explicit argument, and column `j` uses seed `seed + j`). A graph can declare `adjusted_only`: the validator then rejects any output that depends on an unadjusted p-value (a static check; it does not prove the family was complete or the question sound). One program and one receipt hold the whole search and its confirmation.

What this does **not** do: it does not make a hypothesis true, it does not choose the right test, and it cannot detect a flawed question. A reproduced result is not a correct result. The worked experiments in `examples/experiments/` report what was and was not established; the ledger is [FINDINGS.md](FINDINGS.md).

<div dir="rtl" lang="ar">

**الأعداد العلمية والاكتشاف (المسار S)**

في NOVA نوعان `f64` و`f64[]` (IEEE binary64 بقيم منتهية فقط: NaN واللانهاية والقسمة على صفر والجذر التربيعي لعدد سالب كلها أخطاء)، وعمليات إحصائية: مجاميع بـ`math.fsum`، والمتوسط والتباين وارتباط بيرسون وCohen's d، واختبارات التبديل ذات البذرة، وفترات bootstrap المئوية، وتصحيحا Bonferroni وBenjamini–Hochberg. العشوائية تيار SplitMix64 ثابت، فالبذرة نفسها تعطي النتيجة نفسها في كل backend.

بروتوكول الاستكشاف جزء من اللغة لا سكريبت خارجي: العمليتان `core.stats.split.discovery` و`core.stats.split.holdout` تقسّمان البيانات بالبذرة (المصفوفات المتساوية الطول تُقسَّم بالطريقة نفسها)، والعملية `core.stats.confirm.bh` تختار المرشّحين على نصف الاكتشاف (Benjamini–Hochberg) وتؤكدهم على نصف التحقق (Bonferroni على المختارين مع اتفاق إشارة الأثر). والعمليتان `core.stats.scan.corr.r` و`core.stats.scan.corr.p` تختبران عائلة كاملة من الأعمدة المرشَّحة أمام هدف في عملية واحدة (عدد الأعمدة وسيط صريح، والعمود `j` يستعمل البذرة `seed + j`). ويمكن للرسم أن يعلن `adjusted_only` فيرفض المدقّق أي مخرج يعتمد على قيمة p غير مصحَّحة (فحص ساكن؛ لا يثبت اكتمال العائلة ولا سلامة السؤال)، فيظهر حجم العائلة في الرسم وبصمته وفي طول النتيجة. برنامج واحد وإيصال واحد يضمّان البحث والتأكيد معًا.

ما **لا** تفعله: لا تجعل الفرضية صحيحة، ولا تختار الاختبار المناسب، ولا تكشف سؤالًا معيبًا. النتيجة المعادة ليست بالضرورة نتيجة صحيحة. التجارب في `examples/experiments/` تذكر ما ثبت وما لم يثبت، وسجل النتائج في [FINDINGS.md](FINDINGS.md).

</div>

## Roadmap

This section is the canonical plan. **Maintenance rule:** every PR that finishes a stage item, **and every PR that changes anything the README describes, must update the Arabic block together with the English one** (the Arabic text may be shorter but must never be stale). It must also tick its box, update the stage status, and add a line to the [Roadmap log](#roadmap-log) in the same PR. Items are plans unless ticked, and a tick requires code and tests.

Status key: **Done** / **In progress** / **Planned**.

### Direction

NOVA is being shaped into a small language for *reproducible, checkable experiments*: a program, its inputs and its result are bound by SHA-256 digests; the program can state contracts that are checked; and anyone, including the MDM1 Explorer **in the browser with no server**, can re-execute the claim on an independent implementation. A language cannot discover anything by itself. What NOVA aims to provide is that a claimed finding (a counterexample, a checked identity over a finite range) can be independently re-checked, with an explicit list of what is proved and what is merely trusted.

### Standing rules

These come from an external review (ChatGPT, 2026-12-22; an earlier review by Gemini produced #34). They bind every stage:

1. Build on the current repository step by step; no unjustified rewrite, and no working feature removed without a tested replacement.
2. A feature is "done" only with implementation, tests and evidence; a rule not yet enforced is a plan.
3. Successful execution is not evidence of a correct program; a reproduced result is not evidence of a correct hypothesis; the interpreter and verifier are not a security sandbox.
4. No backend may change the meaning of an operation silently: it passes the same conformance suite or declares the operation unsupported (the support matrix records which).
5. Correctness is never traded for speed; any claim that NOVA is faster or safer than another language needs reproducible evidence.
6. A new idea enters the architecture only through a written Decision Register entry (problem, options, evidence, risks, cost, acceptance test).
7. Hardware research waits for measured evidence.

### Trust spectrum

Instead of one word "verified", a result will carry the highest level whose evidence it actually has, and never skips one:

| Level | Meaning | Status today |
|---|---|---|
| Parsed | The source was read | implemented |
| Validated | Structure, types and references passed the validator | implemented |
| Executed | The program ran | implemented |
| Reproducible | An independent implementation re-executed it to the same digests | implemented (receipts; i32/bool in the browser) |
| Contract-verified | The stated contracts held on this run, or a violation was recorded as a refutation | implemented for run-time `ensure` (receipt 0.2); runs without contracts are labelled `none` |
| Proof-checked | A proof artifact was accepted by a small independent checker | planned (Stages 6 and 9) |

Reproducible is not Proof-checked; a run without contracts is labelled as such.

### Ideas taken from other languages

| Source | Idea | Where it lands in NOVA |
|---|---|---|
| Anthropic **Rattle** (research preview, published 17 Dec 2026, Apache-2.0, stated as unmaintained and not audited) | Functions carry `requires`/`ensures` contracts that the toolchain turns into proof obligations; failed proofs block the build unless an explicit `--unproved` mode is used | Stage 5: contracts on graphs, verdicts recorded in receipts, unverified results always labelled as such |
| Rattle | A written threat model that lists the trusted base and known holes; the unverified binary and the front end are admitted to be trusted | Stage 6: `docs/THREAT_MODEL.md` and a "proved vs trusted" table |
| Rattle | Proofs are rechecked by a small independent checker; the self-hosted compiler must reproduce byte for byte | Stage 6: independent re-execution (Python interpreter, Python backend, browser JavaScript) must agree on digests; reproducible-build checks |
| Rattle | Honest scope: proofs do not catch a flawed specification | Stated in every receipt document: a verified receipt says nothing about whether the program tests the right hypothesis |
| Rattle | Agent skills that generate an implementation together with its proof | Stage 10: AI-authoring skills that must emit a program plus contracts plus a receipt |
| Rattle's **AnTT** (proof assistant, dependent types) and **x86-model** (formal model of x86 and Linux processes) | Contracts and proofs written in a small type theory; a formal model of the machine below | Study the interface and principles only (Stage R). Not ported: NOVA gets a proof layer shaped for its own graph model, not a copy of AnTT |
| Go / Zig / C / C++ / Haskell | Simple concurrency; explicit allocation; ABI and low-level control; zero-cost abstraction; pure functions with explicit effects | Candidates, each admitted only through a Decision Register entry (Stage R): effects (Stage 7), memory and ownership design (Stage 7), FFI (Stage 8) |
| WebAssembly | Tiny deterministic spec, validate before run, spec-test suite shared by all engines | Already the model (validator, conformance suite); Stage 8 adds a WASM backend |
| Dafny / Why3 / Lean | Pre/post-conditions, SMT or tactics, proofs as artifacts | Stage 5 (runtime-checked contracts) then Stage 9 (static proofs: exhaustive-range certificates first, an external SMT solver later) |
| Rust | Explicit ownership, no hidden effects, `Result` instead of exceptions, checked arithmetic by default | Checked arithmetic is already the default; capabilities model effects; Stage 7 adds explicit casts and typed errors |
| Austral / Pony / capability systems | Authority is an unforgeable value handed in by the caller | Already present (`Capability`); Stage 7 adds scoping and attenuation |
| Futhark / Halide / MLIR / LLVM IR | Array dataflow, algorithm separated from schedule, SSA, dialects | Graph IR already SSA-like; Stage 10 separates schedule (parallel/GPU) from semantics |
| Nix / Bazel | Hermetic, content-addressed, reproducible builds | Receipts are content-addressed; Stage 6 adds a pinned reproducibility check in CI |
| Elm / total languages | No runtime exceptions in the core; every program terminates | `repeat` is compile-time only, so graphs always terminate; Stage 7 loops will carry static fuel |

### Stages

| Stage | Focus | Status |
|---|---|---|
| 0 | Execution contract and spec | In progress: draft spec; semantics need review and freezing |
| 1 | Core representation, validator, Text syntax, capabilities, limits | Done for the v0.1 subset (100+ conformance cases) |
| 2 | Reference runtime | In progress: checked/wrapping i32, div/rem, bool, inputs, f64 numerics, node traces; lifetimes and execution-time limits remain |
| 3 | Backends | In progress: experimental Python backend (differentially tested); no native backend; Python-only benchmarks |
| 4 | Verifiable discovery | In progress: receipts, browser verifier, Explorer integration, worked example, `repeat` done; a new-result example (4g) remains |
| 5 | Contracts | Done for run-time contracts: `require`/`ensure`, verdicts in receipts (0.2); static proofs are Stage 9 |
| 6 | Independent checking and trusted-base documentation | In progress: threat model and corpus digest agreement done; receipt/proof split, mirror check and reproducible build remain |
| 7 | Language growth | In progress: interpreter execution budget done; `i64` casts, fuel loops, functions planned |
| 8 | More backends (WASM, native) | Planned |
| 9 | Static proofs | Planned |
| 10 | Parallel/GPU scheduling and AI-assisted authoring | Planned |
| 11 | Hardware architecture research | Conditional on measured evidence |
| R | Language research and synthesis (parallel track) | Planned |

#### Stage 4 — Verifiable discovery (in progress)
- [x] 4a Receipt format `nova.receipt/0.1` (canonical JSON, SHA-256) and `nova-receipt make|verify` on two Python backends.
- [x] 4b Worked example: `examples/euler_primes.nova` finds the known counterexample n=40; the receipt verifies and a forged one is rejected. This re-derives a known fact; it demonstrates the pipeline, not a new discovery.
- [x] 4c Compile-time `repeat` unrolling in NOVA Text (macro, not a runtime loop).
- [x] 4d **Browser verifier**: dependency-free JavaScript (`web/`) that re-executes i32/bool receipts locally with Web Crypto; unsupported operations are reported as "unsupported", never as verified. Cross-checked against the Python receipts in CI with Node.
- [x] 4e **Remove the local HTTP bridge** (`nova-serve`): verification runs in the browser, so no server, token or loopback port is needed.
- [x] 4f Explorer integration: MDM1.org PRs #704 (verifier + NOVA lab UI) and #705 (mirror resync that unblocked its CI) merged; Explorer holds a verbatim copy of `web/nova-verify.mjs`, which must be re-copied whenever it changes.
- [x] 4h Discovery/holdout split as a language operation (`core.stats.split.discovery|holdout`): the exploratory protocol (search on one part, confirm on the other) becomes part of a single replayable receipt instead of living in outside scripts. `core.stats.confirm.bh` adds selection on discovery and confirmation on holdout (BH, Bonferroni over the selection, same-sign effect). `core.stats.scan.corr.r|p` runs a whole family of candidate correlations in one operation, so the family size is explicit in the graph (hence in its digest) and in the length of the result. `adjusted_only` (spec §18) makes the validator reject any output that depends on an unadjusted p-value. Next: a second non-known-result example using the pipeline.
- [ ] 4g A second worked example that is not a known result, clearly labelled as to what was and was not established.

#### Stage 5 — Contracts (Rattle-inspired, runtime-checked first)
- [x] `require NODE` / `ensure NODE` in NOVA Text (graph `requires`/`ensures` lists, spec section 16): a failed precondition or postcondition stops the run, on both backends and in the JS verifier.
- [x] Receipts record contract verdicts: `nova.receipt/0.2` (used whenever the graph has `ensure`s) stores `contracts: {ensures, verdicts, outcome}` under its own digest, so a *violated* `ensure` is a verifiable refutation instead of an aborted run with no receipt. Verdicts are recomputed on both Python backends and in the browser verifier; forged or resealed verdicts, 0.1/0.2 downgrades and reserved output names are rejected. A failed `require` still aborts (no result to certify). "Verified" still means *reproduces*; the separate `contracts` field says `holds`, `violated` or `none`.
- [x] An explicit "unchecked" label for runs without contracts: `contracts: "none"` in the verifier result and in the CLI message.
- [x] Conformance fixtures for passing and failing contracts on every backend (`contracts-hold`, `contract-precondition-fails`, `contract-postcondition-fails`).

#### Stage 6 — Independent checking and trusted base
- [ ] A strict schema validator for NOVA-OBS/0.1 archives, independent of the interpreter, before any archive reader is built into NOVA.
- [x] [`docs/THREAT_MODEL.md`](docs/THREAT_MODEL.md): what the receipt proves, what it does not, which code is trusted, known holes, rules for changing the verifier.
- [x] Proved-versus-trusted table: see "Trusted base" and "What a receipt does not prove" in the threat model; update it with every stage.
- [x] Digest agreement across the Python interpreter, Python backend and JavaScript verifier on the valid conformance corpus, in CI (`tests/test_corpus_agreement.py`): 39 receipts match the fixtures' result digests on both Python backends; 27 are re-verified in JavaScript and the other 12 (f64, arrays) are reported `unsupported` there, never `failed`. Invalid cases and effectful cases are out of scope for receipts.
- [ ] Reproducible-build check: two clean builds produce identical artifacts.
- [ ] Split `Execution Receipt` from `Proof Artifact` (a separate format tied to the graph digest and inputs) so a successful run never looks like it carries a proof.
- [ ] CI gates, each separate: unit, conformance, differential, property-based, fuzz, receipt tampering, proof checker, cross-backend, reproducible build, benchmarks. A green CI is evidence within the tested scope only.
- [ ] Optional signatures for authorship (receipts alone do not say who made them).

#### Stage 7 — Language growth
- [x] Execution budgets for the interpreter (`Budget`: node steps and estimated work units; CLI `--max-steps`, `--max-work`; fail closed, interpreter only; memory budget still open), kept separate from validation `Limits`.
- [ ] `i64` and explicit casts; typed error values instead of whole-run failure.
- [ ] Data-dependent loops with static fuel (a mandatory step bound), so termination stays guaranteed.
- [ ] Named subgraphs / functions and modules (imports) with content-hash pinning.
- [ ] Capability scoping and attenuation; effects generalised beyond `Trace.Write` (memory, file, network, device) and granted only by the host, with a per-operation passport (what, which resource, scope, limits, failure modes).
- [ ] Memory and ownership: a written design first (ownership, borrowing, lifetimes, what is checked statically and what at run time), then a validator; no full ownership system before its rules are specified and tested.
- [ ] Per-operation semantic record ("semantic genome"): definition, types, preconditions, effects, failure rules and the backends that support it, generated into the support matrix.
- [ ] Freeze v0.1 semantics and publish a v0.2 draft.

#### Stage 8 — More backends
- [ ] WebAssembly backend with differential tests against the interpreter.
- [ ] Foreign-function interface (Python, C ABI first) with an explicit contract per call: types, memory ownership, effects, errors, trust level; a foreign module is never assumed verified because NOVA called it.
- [ ] Native CPU baselines (C/C++/Rust) in the benchmark harness, then a native backend. No performance claim before measured evidence.

#### Stage 9 — Static proofs
- [ ] Exhaustive-range certificates: a checker proves "for all n in a finite range" claims by complete evaluation, with a size bound.
- [ ] Optional external SMT solver for symbolic contracts; proof artifacts stored next to receipts and rechecked by an independent small checker.

#### Stage 10 — Scheduling and AI-assisted authoring
- [ ] Parallel scheduling and a GPU experiment, with the schedule kept separate from the semantics.
- [ ] Agent skills that produce a program, its contracts and a receipt together, and refuse to report unverified output as verified.

#### Stage 11 — Hardware research
- [ ] Only if earlier stages produce measured evidence that justifies it.

#### Stage R — Language research and synthesis (parallel track)
- [ ] `research/language-matrix/`: one file per source (Rust, C/C++, Python, Go, Zig, Haskell, Lean/Dafny/Why3, Rattle and AnTT, LLVM/MLIR, WebAssembly, OpenMP/CUDA/SYCL) covering types, memory, effects, errors, compiler, safety limits, strengths, weaknesses, what to take, what not to take and why, and cost.
- [ ] `research/DECISION_REGISTER.md`: every adopted or rejected idea with problem, options, evidence, risks, cost and an acceptance test. Comparisons are small runnable models, not essays.
- [ ] Draft v0.2 only after the register covers types, memory, effects and contracts; two independent implementations must agree on every case it adds.

Architecture layers as targeted, not implemented: authoring (Text and later front ends) over the Core Graph (single semantic truth) over type/memory, effects, contracts/proofs, scheduling, then backends, with independent verification and receipts across all of them. Naming: *NOVA Language* (authoring), *NOVA Architecture* (graph, verification, execution), *NOVA Ecosystem* (backends, tools, libraries).

### Roadmap log

- 2026-12-21: Stage 1–3 slices complete (see git history #3–#18); receipts, worked example and `repeat` (Stage 4a–4c) merged; full plan written with Rattle-inspired contracts and trusted-base stages.
- 2026-12-22: Stage 4d browser verifier (`web/`, cross-checked against Python in CI) and 4e removal of the local HTTP bridge merged. Explorer's `nova-runtime-client.js` still targets the removed bridge until 4f.
- 2026-12-22: Stage 4f merged. **Soundness fix**: the first browser verifier ignored graph `requires`/`ensures`, so a forged receipt for a graph whose contract fails verified as "verified". It now enforces contracts and reports any unknown field as `unsupported`; tests forge such receipts. The copy inside Explorer (`research/nova-verify.mjs`) must be refreshed.
- 2026-12-22: Standing rules, trust spectrum, Stage R, receipt/proof split, CI gate list, FFI, effects and memory-design items added after the external reviews. Docs only; nothing new is claimed as implemented. Rattle's components (`rattle`, `antt`, `x86-model`, `skills`) checked against its repository page.
- 2026-12-22: Stage 5 complete for run-time contracts: receipts 0.2 record `ensure` verdicts (a violated `ensure` is a reproducible refutation), verified identically in Python (both backends) and JavaScript. `web/nova-verify.mjs` changed, so Explorer's copy must be refreshed in a separate reviewed PR.
- 2026-12-22: Stage 6 started: `docs/THREAT_MODEL.md` written (what is and is not proved, trusted base, known holes). Docs only.
- 2026-12-22: Stage 7 started: interpreter execution budget (`Budget`: node steps and estimated work units; `--max-steps`, `--max-work`; interpreter only, memory budget still open).
- 2026-12-22: Track S discovery operations: `core.stats.split.discovery|holdout` (seeded discovery/holdout partition) and `core.stats.confirm.bh` (BH selection on discovery, Bonferroni over the selection plus same-sign check on holdout). No scientific result is claimed by these; they make the exploratory protocol part of one replayable receipt.
- 2026-12-22: Track S scan operations `core.stats.scan.corr.r|p`: a family of candidate correlations in one operation with explicit family size and bounded work (counted in the execution budget). The number of candidates is visible in the graph and result length; there is no separate field in the receipt.
- 2026-12-22: `adjusted_only` (spec §18): a graph can declare that no output may depend on an unadjusted p-value; a static taint check in the validator. Limits are listed in the spec; it does not prove the family was complete.
- 2026-12-22: Stage 6: digest agreement on the conformance corpus added to CI (39 receipts; 27 re-verified in the browser verifier).

See also [docs/roadmap.md](docs/roadmap.md) for the earlier per-stage notes; where the two differ, this section wins.

<div dir="rtl" lang="ar">

**قاعدة الصيانة:** كل PR ينهي بندًا في المرحلة يجب أن يحدّث الخانة وحالة المرحلة وسجل الخارطة في الـPR نفسه. البنود خطط ما لم تُعلَّم منجزة، والعلامة تتطلب شيفرة واختبارات. **وكل PR يغيّر شيئًا يصفه الـREADME يحدّث الكتلة العربية مع الإنجليزية معًا** (قد تكون العربية أقصر لكن لا تتأخر).

**الاتجاه:** تتشكل NOVA كلغة صغيرة لـ**تجارب قابلة لإعادة الإنتاج والتحقق**: البرنامج ومدخلاته ونتيجته مربوطة ببصمات SHA-256، ويمكن للبرنامج أن يصرّح بعقود تُفحص، ويمكن لأي طرف (ومنه Explorer داخل المتصفح بلا خادم) إعادة تنفيذ الادعاء على تنفيذ مستقل. اللغة لا تكتشف شيئًا بنفسها؛ ما تقدمه هو أن أي ادعاء (مثال مضاد، تحقق على مدى منتهٍ) يمكن إعادة فحصه باستقلال مع قائمة صريحة بما أُثبت وما هو موثوق فحسب.

**أفكار مأخوذة من لغات أخرى:** Rattle (من Anthropic): عقود `requires`/`ensures` ونموذج تهديد يذكر الأساس الموثوق؛ WebAssembly: مواصفة صغيرة حتمية وتحقق قبل التنفيذ؛ Dafny/Lean: شروط قبلية وبعدية وبراهين كملفات؛ Rust: لا آثار خفية وحساب مفحوص؛ Nix: إيصالات معنونة بالمحتوى.

| المرحلة | المحور | الحالة |
|---|---|---|
| 0 | عقد التنفيذ والمواصفات | قيد التنفيذ (مسودة) |
| 1 | التمثيل الأساسي والمدقّق والصيغة النصية والصلاحيات والحدود | منجزة لمجموعة v0.1 الفرعية |
| 2 | المفسّر المرجعي | قيد التنفيذ |
| 3 | واجهات التنفيذ | قيد التنفيذ (backend Python تجريبي) |
| 4 | الاكتشاف القابل للتحقق | قيد التنفيذ: الإيصالات ومتحقق المتصفح وتكامل Explorer وأمثلة منجزة |
| 5 | العقود | منجزة للعقود أثناء التشغيل: `require`/`ensure` وأحكامها مسجَّلة في الإيصالات (0.2)؛ البراهين الساكنة في المرحلة 9 |
| 6 | الفحص المستقل ووثيقة الأساس الموثوق | قيد التنفيذ: كُتبت وثيقة نموذج التهديد؛ تطابق البصمات في CI وفصل الإيصال عن البرهان مخططان |
| 7 | نمو اللغة (i64، حلقات بوقود، دوال) | قيد التنفيذ: ميزانية التنفيذ منجزة؛ والبقية مخططة |
| 8 | واجهات إضافية (WASM وأصلية) | مخططة |
| 9 | البراهين الساكنة | مخططة |
| 10 | الجدولة المتوازية والتأليف بمساعدة الذكاء الاصطناعي | مخططة |
| 11 | أبحاث العتاد | مشروطة بأدلة مقيسة |
| R | بحث اللغات وتركيب أفضل أفكارها (مسار موازٍ) | مخططة |

**سجل الخارطة** (ترجمة كاملة لما في القسم الإنجليزي):

- 2026-12-21: اكتملت شرائح المراحل 1–3؛ ودُمجت الإيصالات والمثال التطبيقي و`repeat` (المراحل 4أ–4ج)؛ وكُتبت الخطة الكاملة بعقود مستوحاة من Rattle ومراحل الأساس الموثوق.
- 2026-12-22: دُمج متحقق المتصفح (4د) وأُزيل جسر HTTP المحلي (4هـ). ما زال `nova-runtime-client.js` في Explorer يشير إلى الجسر المحذوف حتى المرحلة 4و.
- 2026-12-22: دُمجت المرحلة 4و. **إصلاح سلامة:** أول متحقق متصفح كان يتجاهل `requires`/`ensures`، فكان إيصال مزوَّر لرسم يفشل عقده يُعرض «متحقَّقًا». صار يفرض العقود ويعدّ أي حقل مجهول «غير مدعوم»، والاختبارات تزوّر إيصالات كهذه. ويجب تحديث النسخة داخل Explorer.
- 2026-12-22: أُضيفت القواعد الثابتة وطيف الثقة والمرحلة R وفصل الإيصال عن البرهان وقائمة بوابات CI وبنود FFI والآثار وتصميم الذاكرة بعد المراجعات الخارجية. توثيق فقط؛ لا يُدّعى جديد منجز. وفُحصت مكوّنات Rattle مقابل صفحة مستودعه.
- 2026-12-22: اكتملت المرحلة 5 للعقود أثناء التشغيل: إيصالات 0.2 تسجّل أحكام `ensure` (والـ`ensure` المنتهَك دحض قابل للإعادة)، ويُتحقق منها بالطريقة نفسها في Python (الـbackendان) وJavaScript. تغيّر `web/nova-verify.mjs` فتُحدَّث نسخة Explorer في PR مراجَع منفصل.
- 2026-12-22: بدأت المرحلة 6: كُتبت `docs/THREAT_MODEL.md` (ما يثبت وما لا يثبت والأساس الموثوق والثغرات المعروفة). توثيق فقط.
- 2026-12-22: بدأت المرحلة 7: ميزانية تنفيذ للمفسّر (خطوات ووحدات عمل؛ `--max-steps` و`--max-work`؛ للمفسّر فقط وميزانية الذاكرة مفتوحة).
- 2026-12-22: عمليات الاكتشاف في المسار S: `core.stats.split.discovery|holdout` و`core.stats.confirm.bh`. لا تُدّعى بها نتيجة علمية؛ هي تجعل بروتوكول الاستكشاف جزءًا من إيصال واحد قابل للإعادة.
- 2026-12-22: عمليات المسح في المسار S: `core.stats.scan.corr.r|p`: عائلة ارتباطات مرشَّحة في عملية واحدة بحجم عائلة صريح وعمل محدود (يُحتسب في ميزانية التنفيذ). عدد المرشّحين ظاهر في الرسم وفي طول النتيجة؛ ولا يوجد حقل مستقل له في الإيصال.
- 2026-12-22: `adjusted_only` (المواصفة §18): يعلن الرسم أن لا مخرج يعتمد على قيمة p غير مصحَّحة؛ فحص تلوّث ساكن في المدقّق. حدوده مذكورة في المواصفة، ولا يثبت اكتمال العائلة.

**قواعد ثابتة** (من مراجعة خارجية): لا إعادة كتابة بلا مبرر؛ لا تُعد ميزة منجزة بلا شيفرة واختبارات؛ نجاح التنفيذ ليس دليل صحة؛ لا يغيّر أي backend دلالة عملية بصمت؛ لا ادعاء أداء بلا قياس؛ لا تدخل فكرة جديدة إلا عبر سجل قرارات. **سلّم الثقة** بدل كلمة «متحقَّق» وحدها: Parsed ثم Validated ثم Executed ثم Reproducible ثم Contract-verified ثم Proof-checked، ولا يُقفز مستوى. والمستوى الأخيران مخططان، أما Reproducible فمنفَّذ.

التفاصيل الكاملة وبنود كل مرحلة وسجل التغييرات في القسم الإنجليزي أعلاه. وللمسار العلمي (أعداد f64 والإحصاء واختبارات التبديل) انظر [docs/roadmap.md](docs/roadmap.md). والنتائج المنجزة والمثبتة والمكتشفة مسجلة في [FINDINGS.md](FINDINGS.md).

</div>

## Current limitations

- The NOVA Text grammar is a draft. It has no imports, user-defined operations, or runtime control flow; `repeat` is compile-time unrolling only.
- Receipts prove reproducibility only: no signatures, no effectful graphs, and the Explorer does not verify them yet.
- No native compiler backend, production runtime, secure sandbox, or hardware implementation exists.
- Effect and capability support is a first slice: one effect, no delegation, expiry, scoping, or resource model; capabilities are in-process Python objects, so the interpreter is still not a security boundary.
- The operation catalog and v0.1 semantics are drafts.
- No benchmark demonstrates that NOVA is faster, smaller, or more productive than existing alternatives.
- The interpreter is a reference prototype, not a security boundary.

<div dir="rtl" lang="ar">

- صياغة NOVA Text مسودة: بلا استيراد أو عمليات معرّفة من المستخدم أو تحكم وقت تشغيل؛ و`repeat` فك تجميعي فقط.
- الإيصالات تثبت قابلية إعادة الإنتاج فقط: بلا توقيعات ولا رسوم ذات آثار.
- لا يوجد backend أصلي أو بيئة تشغيل إنتاجية أو sandbox آمن أو عتاد.
- دعم الآثار والصلاحيات شريحة أولى: أثر واحد وبلا تفويض أو انتهاء أو نطاق؛ والمفسّر ليس حدًا أمنيًا.
- كتالوج العمليات ودلالات v0.1 مسودة.
- لا يوجد قياس يُظهر أن NOVA أسرع أو أصغر أو أكثر إنتاجية من البدائل.

</div>

## Repository layout

~~~text
.
├── README.md
├── src/nova/       # Validator, interpreter, Python backend, CLI, receipts
├── tests/          # Validator, parser, receipts, browser-verifier and conformance tests
├── web/            # Browser receipt verifier (static, no server)
├── conformance/    # Data-driven valid/invalid fixtures
├── docs/
├── spec/
└── examples/
~~~

<div dir="rtl" lang="ar">

بنية المستودع موضحة أعلاه بالإنجليزية (الأسماء نفسها).

</div>

## Contributing

A proposal should include the problem, exact semantics, input/output types, effects and authority requirements, failure cases, security implications, a minimal example, conformance tests, and expected performance costs. Do not describe a feature as implemented until code and tests demonstrate it.

<div dir="rtl" lang="ar">

**المساهمة**

ينبغي أن يتضمن أي اقتراح: المشكلة، والدلالة الدقيقة، وأنواع المدخلات والمخرجات، والآثار ومتطلبات الصلاحيات، وحالات الفشل، والاعتبارات الأمنية، ومثالًا صغيرًا، واختبارات مطابقة، والتكلفة المتوقعة للأداء. لا تصف ميزة بأنها منفذة قبل أن تثبت الشيفرة والاختبارات ذلك.

</div>

## License

MIT. See [LICENSE](LICENSE).

<div dir="rtl" lang="ar">

**الترخيص**

MIT. انظر ملف [LICENSE](LICENSE).

</div>
