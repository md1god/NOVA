# NOVA RFC: Proof artifacts and verification claims (proposal 001)

**Status: draft; design only, not implemented or accepted.**  
**Scope:** define how NOVA may represent machine-checked proof claims without confusing them with validation, tests, runtime contracts, or reproducible receipts.  
**Compatibility:** this proposal does not change Core Graph v0.1, receipt formats 0.1/0.2, or current verifier labels.

## 1. Problem

NOVA currently has several useful but different forms of evidence:

- static validation establishes that a module conforms to the implemented schema and operation rules;
- a conformance suite checks selected examples and boundary cases;
- `require` and `ensure` evaluate boolean conditions during one execution;
- a receipt lets another implementation replay that execution and compare the recorded result;
- an independent numerical oracle checks selected values against another mathematical procedure.

These are not interchangeable. In particular, an `ensure` that passes for one input does not prove the condition for all inputs, and a receipt proves reproducibility under the recorded semantics, not the truth of the program's claim.

Rattle demonstrates a more ambitious direction: contracts can generate proof obligations over an intermediate representation, and compiler stages can carry explicit semantic-preservation obligations. NOVA should study that architecture while making its own proof boundary, assumptions, and trusted base explicit.

## 2. Normative vocabulary for evidence

Implementations and user interfaces MUST use distinct terms:

| Term | Minimum meaning | Does not imply |
|---|---|---|
| `parsed` | A supported frontend accepted the source and produced a module | Type or semantic validity |
| `validated` | The NOVA validator accepted the module under a named Core and operation registry version | Execution, safety, or correctness for all inputs |
| `tested` | A named finite test corpus passed, with its version and coverage recorded | Exhaustive behavior or proof |
| `contract_checked` | Declared runtime contracts were evaluated for a specific execution | Truth for other inputs |
| `reproduced` | A named verifier re-executed a receipt and matched its recorded outputs | Authorship, intent, or truth of a hypothesis |
| `independently_reproduced` | At least one implementation independent in the explicitly stated components reproduced the result | Formal proof or a fully independent trusted base |
| `formally_proved` | A designated proof checker accepted a proof artifact for an exact proposition under an explicit set of assumptions | Anything outside the proposition, assumptions, model, and checker |
| `refinement_checked` | A proof establishes that one implementation stage preserves a specified source/Core semantics into a specified target model | Correctness of unmodeled hardware, firmware, OS, or environment |

The bare word **verified** MUST NOT be used as a universal status. For backward compatibility, current receipt UIs may continue to display `verified` only when they also explain that it means **reproduced by this receipt verifier**. New proof statuses MUST be separate fields and MUST NOT overwrite receipt reproducibility status.

## 3. Proof claim model

A future proof claim is a typed proposition, not a free-form assertion string. Its canonical record MUST bind at least:

- claim schema identifier and version;
- exact proposition encoding and proposition digest;
- module format version and Core semantic version;
- canonical Core module digest and selected graph/function identity;
- every referenced operation identifier and semantic version;
- theorem parameters and their NOVA types;
- assumptions, axioms, external contracts, and environmental model identifiers;
- proof artifact format and digest;
- checker identifier, checker semantic version, and checker binary/source digest;
- target model and toolchain identity when the claim concerns compilation or execution;
- status, creation provenance, and invalidation dependencies.

A record that omits a required binding is incomplete and MUST NOT be reported as `formally_proved`.

The proposition must be machine-interpretable. Human-readable text is explanatory metadata only and cannot change the proposition. Unknown claim fields, proposition forms, operation versions, assumptions, or proof formats MUST fail closed as invalid or unsupported; they must never be silently ignored.

### 3.1 Candidate envelope schema

A first **proposed data-shape schema** is available at [`docs/schemas/nova-proof-artifact-0.1.schema.json`](schemas/nova-proof-artifact-0.1.schema.json). It defines the outer subject, proposition payload, assumptions, proof payload, and producer fields.

This JSON Schema is not yet normative and is not a proof checker. It cannot establish that base64 payloads decode to canonical proposition/proof bytes, that their SHA-256 digests match, that a proposition is well typed, that assumptions are sound, or that a proof is valid. Those checks belong to a future independent checker and semantic specification. The schema MUST NOT be described as implementing formal verification.

## 4. Proof obligation classes

NOVA should distinguish at least these obligation classes:

1. **Functional correctness:** for specified inputs satisfying preconditions, the implementation's result satisfies the postcondition.
2. **Memory and resource safety:** accesses respect bounds, ownership/lifetime rules, and declared resource invariants.
3. **Termination:** the program terminates under stated preconditions and mathematical model.
4. **Effect/authority safety:** all observable effects are declared, ordered, and authorized by the host.
5. **Compiler refinement:** each lowering stage preserves the semantics of the preceding representation.
6. **Target correspondence:** the modeled target behavior corresponds to the actual target hardware and operating environment.

Proving one class MUST NOT silently imply another. For example, functional correctness does not establish termination; a memory-safety proof does not establish absence of timing side channels; a proof about an x86 model does not by itself prove that a physical processor and kernel perfectly implement that model.

## 5. Assumptions and trusted base

Every proof claim MUST separate:

- **proved facts** accepted by the checker;
- **assumptions/axioms** accepted without proof in the current artifact;
- **trusted implementation components** required for the checker or proof-producing pipeline;
- **environmental conditions** that must hold outside NOVA.

Foreign-function calls, host callbacks, system calls, cryptographic primitives, hardware behavior, compiler bootstrapping, build caches, and external services are not proved merely because their interfaces have contracts. Their contracts are assumptions unless a separate proof artifact establishes them.

A proof report MUST present assumptions prominently. It MUST NOT collapse a theorem with assumptions into an unconditional guarantee.

The initial proof checker should be small, deterministic, independently executable, and separate from any solver or AI agent that constructs candidate proofs. Solvers, search procedures, compilers that emit proof terms, and AI agents are untrusted proof producers: only the checker decides whether a proof object is accepted. Any checker bug or kernel axiom becomes part of the trusted base and must be documented.

## 6. Source-to-target chain

A future verified compilation claim should be a chain of separately checkable links:

`NOVA source -> canonical Core -> validated/typed Core -> lowered IR -> target code -> target machine model`

Each link MUST identify:

- input and output digests;
- the transformation implementation and version;
- the semantic relation being established;
- the proof artifact and checker;
- assumptions and unsupported constructs.

A missing link breaks the end-to-end claim. A proof for one lowering stage cannot be presented as proof for the entire chain. A backend that cannot establish a required refinement must be labeled unverified for that claim, even when it passes conformance tests.

The first NOVA milestone should stop at Core-level functional propositions. Machine-code refinement and processor/OS correspondence remain later milestones, not launch requirements.

## 7. Relationship to current NOVA receipts

Proof artifacts MUST remain separate from current execution receipts at first.

- `nova.receipt/0.1` and `nova.receipt/0.2` keep their existing meanings and schemas.
- Existing receipt digests bind the embedded module, inputs, result, and current contract verdicts; they do not bind a formal theorem or proof checker.
- A future proof envelope may reference a receipt digest, but replaying a receipt does not create or validate a proof.
- A passing runtime `ensure` remains a `contract_checked` fact for that run.
- If a receipt's module, inputs, result, or declared backend evidence changes, the receipt must be re-verified independently of any proof envelope.

This separation avoids retroactively assigning formal-proof semantics to existing data.

## 8. Invalidation rules

A proof claim MUST be marked `stale` or rechecked when any dependency changes, including:

- canonical Core content or proposition;
- Core semantic version or referenced operation semantic version;
- an assumption, external contract, or target model;
- proof artifact or proof format;
- checker identity/version/digest;
- a compiler stage or target ABI covered by a refinement claim.

Documentation-only changes do not automatically invalidate a proof unless the normative proposition, assumptions, or referenced specification changed. The artifact must name the exact normative specification digest to make that decision reproducible.

Statuses should be at least: `accepted`, `rejected`, `unsupported`, `stale`, and `incomplete`. A stale or incomplete artifact is never a successful proof.

## 9. AI-assisted proof workflow

AI agents may:

- propose invariants and pre/postconditions;
- generate proof obligations from a typed Core specification;
- search for proof terms or invoke untrusted solvers;
- explain a checker diagnostic;
- suggest smaller lemmas and counterexamples.

AI agents MUST NOT:

- self-certify a proof;
- convert a failed or unsupported check into success;
- omit assumptions to make a theorem appear stronger;
- change the proposition after a proof was checked without invalidating the artifact;
- claim that generated code is proved merely because the source contract passed.

The reproducible workflow is: generate candidate -> check exact proposition -> record proof and assumptions -> bind artifact digests -> independently re-run checker -> publish status. A human-readable explanation accompanies, but never substitutes for, the machine-checkable artifact.

## 10. Proposed implementation sequence

1. Adopt the evidence vocabulary and keep current receipt semantics unchanged.
2. Define a canonical typed proposition subset for scalar Core functions, initially without recursion, mutable memory, effects, or FFI.
3. Select a proof representation and checker only after comparing trusted-base size, auditability, portability, proof-term stability, and integration cost. Lean/AnTT and solver-generated certificates are candidates for study, not selected dependencies.
4. Build a prototype that proves a small arithmetic function's postcondition, and negative cases where the precondition is insufficient or the proposition is false.
5. Make CI invoke the independent checker and reject stale, malformed, or assumption-incomplete artifacts.
6. Extend to loops only after an explicit invariant and termination measure model exists.
7. Study compiler refinement after Core semantics and representative backends stabilize.

## 11. Acceptance gates

This RFC is not accepted until:

- evidence terms and proof statuses are used consistently in CLI, receipts, browser UI, and documentation;
- the proposition and proof-envelope schemas are versioned and closed;
- the checker is independently runnable and its trusted base is documented;
- positive, negative, malformed, stale, and assumption-heavy artifacts have fixtures;
- a proof is checked independently of its producer;
- no current v0.1 receipt or runtime contract is mislabeled as a formal proof;
- security and language-design review examine the proposition language and kernel boundary.

## ملخص عربي

هذه الوثيقة **مسودة تصميم وليست ميزة منفّذة**. هدفها منع الخلط بين التحقق البنيوي والاختبارات والعقود وقت التشغيل وإعادة تنفيذ الإيصالات والإثبات الرياضي الآلي.

تقترح مصطلحات منفصلة لكل نوع من الأدلة، وتطلب أن يرتبط أي إثبات مستقبلي بالصيغة الدقيقة للادعاء، وبصمة Core، وإصدارات العمليات، والافتراضات، وأداة التحقق. كما تفصل بين صحة النتيجة وسلامة الذاكرة وانتهاء التنفيذ وصحة الترجمة ومطابقة العتاد الحقيقي.

المبدأ الأهم المستفاد من Rattle هو أن النموذج أو أداة الذكاء الاصطناعي قد تقترح البرهان، لكنها لا تصدّق نفسها؛ الذي يقبل البرهان هو مدقّق مستقل صغير وواضح الحدود. وحتى تنفيذ ذلك، تظل إيصالات NOVA الحالية دليلًا على قابلية إعادة التنفيذ فقط، وتظل `ensure` فحصًا لعملية تشغيل واحدة، لا برهانًا على جميع المدخلات.
