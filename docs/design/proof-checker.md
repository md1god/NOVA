# U12-2 — bounded propositional proof kernel

**Status:** implemented as a small, independently callable proof-term checker; formal claims about NOVA programs remain incomplete.

## Supported proposition format

The kernel accepts canonical UTF-8 JSON formula trees in `nova.proposition/0.1`. Every expression is a closed one-field object:

- `{"atom":"P"}` — an ASCII propositional atom.
- `{"false":true}` — falsity.
- `{"and":[left,right]}`, `{"or":[left,right]}`, and `{"implies":[left,right]}` — binary connectives.

Implication is a formula constructor, not a built-in claim that a NOVA operation implements it. There are no quantifiers, arithmetic predicates, equality theories, user callbacks, or evaluator hooks.

## Proof-term rules

The proof payload is canonical JSON using `nova.proof-term/0.1`. The kernel implements the following closed rules:

- `assumption`: use a named, in-scope premise.
- `imp_intro` / `imp_elim`: introduce and apply implication.
- `and_intro` / `and_elim_left` / `and_elim_right`: construct and project conjunctions.
- `or_intro_left` / `or_intro_right` / `or_elim`: construct a disjunction and eliminate it with two branches that establish the same conclusion.
- `false_elim`: derive a target formula from an explicit falsity premise.

Introduction rules create a local scope. An identifier cannot shadow an existing premise, branch assumptions must match the corresponding disjunct, and no local assumption escapes its scope. Every node has an exact field set; unknown rules and fields fail closed.

The checker validates the final conclusion against the artifact proposition. Artifact assumptions are imported as explicit premises by ID. A checked result therefore means only: *this proof tree derives this proposition from these listed assumptions*.

## Resource and input boundaries

- The proof, proposition and assumption payloads must be canonical UTF-8 JSON carried in canonical base64 with valid envelope SHA-256 digests.
- Each decoded payload is at most 1,000,000 bytes.
- A formula tree has at most 4,096 nodes and depth 64.
- A proof tree has at most 10,000 nodes and depth 64.
- At most 1,024 assumptions are accepted.
- Duplicate JSON object fields, unknown rules/connectives, unsupported languages/versions and mismatched conclusions are rejected or reported unsupported. No code, callback, plugin or `eval` is executed.

## Report semantics and trust boundary

`proof_artifact_report` now emits `nova.proof-artifact-report/0.2`. Its `proof_check.status` is `checked`, `rejected` or `unsupported`; `checker` identifies `nova.propositional-kernel/0.1`.

The report deliberately keeps `formal_status: incomplete` even when the propositional derivation is checked. The subject module digest and operation list are envelope metadata only: this kernel does not prove that the NOVA graph, interpreter, compiled backend, WASM output or native code implements the proposition. It also does not validate the truth of external-contract, environment, target-model or foreign-function assumptions. The kernel implementation and its runtime are in the trusted computing base; no independent reimplementation or external solver is claimed.

Out of scope: arithmetic/bit-vector decision procedures, quantifiers, induction, SMT, refinement-type proofs, separation logic, memory-safety proofs, termination proofs, compiler refinement, target correspondence, signatures, authenticated proof provenance, and proof-carrying code.

## العربية

**الحالة:** أُضيف مدقّق صغير مستقل لشهادات الاستدلال في جزء محدود من منطق القضايا، لكن إثبات صحة برامج NOVA أو المترجم ما زال غير مكتمل.

تُمثّل القضية في JSON معياري من الإصدار `nova.proposition/0.1`: ذرات نصية، أو `false`، أو روابط ثنائية `and` و`or` و`implies`. ويقبل البرهان قواعد مغلقة فقط: الفرض، وإدخال/استخدام الاستلزام، وإدخال/استخراج الاقتران، وإدخال/حذف الفصل، والاستنتاج من التناقض. لا توجد تعبيرات ينفذها المستخدم أو دوال أو `eval`.

يفحص المدقّق أن شجرة البرهان تنتج القضية المطلوبة انطلاقًا من الفروض المعلنة صراحة. ويمنع خروج الفروض المحلية من نطاقها، وتضارب أسماء الفروض، وعدم تطابق فرعي الفصل، والحقول أو القواعد غير المعروفة. الحدود: مليون بايت لكل حمولة مفكوكة، و4096 عقدة/عمق 64 للقضية، و10000 عقدة/عمق 64 للبرهان، و1024 فرضًا كحد أقصى.

نجاح الفحص يعني أن الاشتقاق المنطقي صحيح نسبةً إلى الفروض المدرجة فقط. **لا يعني** أن الرسم أو التنفيذ أو الشيفرة الثنائية تحقق القضية، ولا يثبت صحة الفروض الخارجية. لذلك يبقى `formal_status` مساويًا لـ`incomplete` حتى عند نجاح المدقّق. ولا ندّعي دعم الحساب أو الكمّيات أو SMT أو إثبات سلامة الذاكرة أو صحة المترجم.

STATUS: partial
