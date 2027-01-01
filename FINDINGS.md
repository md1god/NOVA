# FINDINGS — what was built, proven and discovered · ما نُفِّذ وما ثبت وما اكتُشف

This file is the honest ledger of NOVA. **Update it in the same PR whenever something is finished, verified or found.**
Categories: *Implemented* (code + tests), *Verified* (checked by an independent means), *Discovered* (a result about the
world, with its evidence and its limits), *Rejected* (looked promising, did not hold).

<div dir="rtl" lang="ar">

هذا الملف سجل صادق لمشروع NOVA. **يُحدَّث في الـPR نفسه كلما انتهى شيء أو تم التحقق منه أو اكتُشف.**
الفئات: *منفَّذ* (شيفرة واختبارات)، *متحقَّق* (بوسيلة مستقلة)، *مكتشَف* (نتيجة عن العالم مع دليلها وحدودها)، *مرفوض* (بدا واعدًا ولم يصمد).

</div>

## Verified status snapshot · ملخص الحالة المثبتة (2026-12-31)

- **Verified (merged):** `main` is `5ff48aaa949fcb3a73abe2b70c705247f1e81a88` (2026-12-31). PRs #506/#515/#517/#519/#520/#524/#525/#529/#526/#527/#528/#530/#531/#532/#534/#535/#536/#538/#539/#540/#541/#542 merged with required CI checks.
- **Implemented, pending merge/CI:** PR [#517](https://github.com/md1god/NOVA/pull/517) (`agent/cs/u2-7-verifier-refinement`, head `25c95e1`) fixes `web/nova-verify.mjs` to check refinement declarations/domains with Core-matching semantics for `core.input`/`core.const` (i32/i64/u64 base, bounds, const in-domain) and rejects out-of-domain forged receipt inputs as `failed` (not `verified`). Regression reproduced before fix (`failed != verified` for valid refined receipt) and covered by `tests/test_browser_verifier.py::BrowserVerifierTests.test_refinement_receipt_domain_is_checked` and updated `tests/test_refinement_syntax.py` browser case; local Codespace run: `PYTHONPATH=src:tests python3 -m unittest tests.test_browser_verifier -v` => 33 tests OK. Merge only after required CI checks pass.
- **Task-record reconciliation (2027-01-01, finish-all pass):** `tools/autopilot_tasks.json` contains 128 IDs. Records on `agent/finish-all`: **75 complete / 53 partial / 0 not started / 128 total** (0 missing, 0 no-status-line). Evidence table: [docs/ROADMAP-PROGRESS.md](docs/ROADMAP-PROGRESS.md). This is record reconciliation from exact final STATUS lines, not fresh rerun proof for every historical task.
- **Autopilot/Codex (evidence-limited):** dispatch run [52931728000](https://github.com/md1god/NOVA/actions/runs/52931728000) is pending/queued by concurrency behind [52924862475](https://github.com/md1god/NOVA/actions/runs/52924862475). Run 52924862475 shows `Validate Codex CLI subscription auth` success in Actions but remained in `Run the autopilot` with no observed progress/log update during this pass; no end-to-end proof that all three configured models executed real tasks. Actions vars show `CODEX_AUTOPILOT_MODELS=gpt-6.3-astra,gpt-6.2-sol,gpt-6.1-terra`, `NOVA_AUTOPILOT_ENABLED=true`; `CODEX_AUTH_JSON` secret exists by name only (value not inspected). Local Codex CLI (no secrets printed): `codex-cli 0.180.0`, ChatGPT login active, `codex exec` returned `OK`.
- **Repo hygiene:** stale/conflicting PRs #486/#509/#513 closed with evidence and their branches deleted. `feat/refinement-text` remains unmerged (needs file-by-file comparison before deletion). No autopilot runs were canceled.

<div dir="rtl" lang="ar">

- **متحقق (مدمج):** `main` عند `5ff48aaa949fcb3a73abe2b70c705247f1e81a88` (2026-12-31) بعد دمج PRs المذكورة أعلاه مع CI أخضر.
- **منفذ (بانتظار CI/الدمج):** PR [#517](https://github.com/md1god/NOVA/pull/517) (الرأس `25c95e1`) يصلح `web/nova-verify.mjs` ليفحص إعلان/مجال refinement بدلالات مطابقة لـCore لـ`core.input`/`core.const` (أساس i32/i64/u64، الحدود، وثبات مجال const) ويرفض قيم receipt المزورة خارج المجال كنتيجة `failed` (وليس `verified`). أُعيد إنتاج العلة قبل الإصلاح (`failed != verified` لإيصال refined صحيح) ويغطيها `tests/test_browser_verifier.py::BrowserVerifierTests.test_refinement_receipt_domain_is_checked` وتحديث حالة المتصفح في `tests/test_refinement_syntax.py`؛ تشغيل Codespace المحلي: `PYTHONPATH=src:tests python3 -m unittest tests.test_browser_verifier -v` => 33 اختبارًا ناجحًا. لا دمج قبل نجاح فحوصات CI المطلوبة.
- **مطابقة سجلات المهام (2027-01-01، تمريرة finish-all):** `tools/autopilot_tasks.json` يحتوي 128 معرّفًا. السجلات: **75 مكتملة / 53 جزئية / 0 غير مبتدأ / 128** (0 مفقودة، 0 بدون سطر STATUS). جدول الأدلة: [docs/ROADMAP-PROGRESS.md](docs/ROADMAP-PROGRESS.md). هذه مطابقة سجلات وليست إعادة تشغيل حديثة لكل مهمة تاريخية.
- **Autopilot/Codex (دليل محدود):** التشغيل [52931728000](https://github.com/md1god/NOVA/actions/runs/52931728000) pending/queued بسبب concurrency خلف [52924862475](https://github.com/md1god/NOVA/actions/runs/52924862475). أظهر 52924862475 نجاح `Validate Codex CLI subscription auth` داخل Actions لكنه بقي في `Run the autopilot` دون تقدم/تحديث سجل ملحوظ خلال هذه المراجعة؛ لا يوجد إثبات طرف-إلى-طرف لتنفيذ النماذج الثلاثة لمهام حقيقية. متغيرات Actions: `CODEX_AUTOPILOT_MODELS=gpt-6.3-astra,gpt-6.2-sol,gpt-6.1-terra` و`NOVA_AUTOPILOT_ENABLED=true`؛ و`CODEX_AUTH_JSON` موجود بالاسم فقط. دليل Codex المحلي (بدون أسرار): `codex-cli 0.180.0`، تسجيل ChatGPT فعّال، و`codex exec` أعاد `OK`.
- **نظافة المستودع:** أُغلقت PRs القديمة/المتعارضة #486/#509/#513 مع دليل وحُذفت فروعها. بقي `feat/refinement-text` غير مدموج (يحتاج مقارنة ملف-بملف قبل الحذف). لم تُلغَ أي تشغيلات Autopilot.

</div>

## Implemented · منفَّذ
- 2026-12-31: U2-4 typed errors/explicit casts/diagnostics (partial slice): added `tests/test_diagnostics_and_casts.py` (6 tests) proving stable NovaError code/category/payload/hint diagnostics for explicit i64/u64 cast failures and typed text-parse validation errors; enriched cast overflow payloads (`from_type/to_type/value`) and fixed `diagnostic_for()` to use `hint_for_code()`. Evidence: `PYTHONPATH=src python3 -m unittest tests.test_diagnostics_and_casts -v` and `tests.test_error_taxonomy tests.test_cli_json_errors` (26 tests) OK on Codespace. Remaining: full language-wide structured diagnostics/cast-surface coverage is not complete. · U2-4 (شريحة جزئية): اختبارات/تشخيصات مستقرة لأخطاء التحويل الصريح وأخطاء تحليل NOVA Text؛ ما زالت التغطية التشخيصية الكاملة على اللغة غير مكتملة.

- 2026-12-29: S3-2 contract/test reconciliation (partial, no overclaim): refreshed the contract status and regression test to reflect the current bounded `core.file.read.bytes` implementation and Core `bytes` type; Audio.Read, general C8 expiry/delegation wire format, long-lived audio handles, and OS sandbox guarantees remain unimplemented/open. CI failure root cause was a stale documentation assertion, not a runtime failure. · مواءمة عقد واختبار S3-2 (جزئية ودون مبالغة): تحديث الحالة والاختبار ليعكسا تنفيذ File.Read المحدود ونوع bytes؛ وتبقى Audio.Read ودورة حياة C8 العامة ومقابض الصوت والعزل غير منفذة.
- 2026-12-30: S3-2 File.Read TOCTOU hardening (implemented, CI pending): after path preflight, the read now walks the granted root and requested components through directory descriptors with `O_NOFOLLOW`, opens the final file without following symlinks, verifies the opened descriptor is a regular file, and reads at most `max_bytes + 1`. Deterministic regressions swap the final file or an intermediate directory for a symlink after preflight; both must fail closed. Hosts without the required descriptor-relative primitives reject File.Read rather than falling back to a racy string-path open.


- 2026-12-29: Native AOT shared-corpus verification (implemented, partial; independently exercised): PRs [#413](https://github.com/md1god/NOVA/pull/413) and [#414](https://github.com/md1god/NOVA/pull/414) merged the restricted C11 `i32`/`bool` native bootstrap and `nova-conformance --backend native` adapter. CI run [52561970159](https://github.com/md1god/NOVA/actions/runs/52561970159) reports, on Python 3.10/3.12/3.13, Native 95/146 fixtures passed, 51 unsupported skipped, 0 failed; Interpreter/Python 146/146 each; WASM 102/146 with 44 unsupported skipped; 1,441 unit tests per version (five optional skips); and f64 oracle success on Ubuntu x64/ARM64. The shared harness explicitly skips unsupported native cases rather than counting them as passes. This remains partial: native types are `i32`/`bool`, control-flow/effect/array/string support and stable ABI/FFI are absent, and native runtime errors are not yet the full stable C6 payload. The f64 oracle does not establish native f64 support. · تحقق AOT الأصلي عبر مجموعة المطابقة المشتركة: 95 حالة ناجحة و51 تخطيًا معلنًا وصفر إخفاقات؛ مع بقاء حدود الدعم الأصلية كما هي.

- 2026-12-29: Native AOT bootstrap (implemented, partial): added `nova-native` and `src/nova/native.py`, validating NOVA Text/Core Graph and lowering the restricted `i32`/`bool` Core subset to generated C11 before invoking the host C compiler. The subset includes checked i32 add/sub/mul/div/rem and wrapping add/sub/mul, i32 comparisons, boolean operations, positional runtime inputs, JSON outputs, graph `require`/`ensure`, fail-closed unsupported features, compiler timeout, and atomic output publication. Portability hardening now explicitly performs wrapping arithmetic in `uint64_t` before narrowing to `uint32_t`; tests cover wrapping add/sub/mul boundaries and checked `INT32_MIN / -1` versus `% -1`. CI on code commit `c1acb2c6b7c83f2a4b5fdee564f54e6bc864d6ce` passed; the general native compiler, other types, loops/regions/effects, stable ABI/FFI, cross-compilation, debug info, and sandbox remain unsupported. · مسار AOT أصلي تجريبي جزئي؛ أضيفت معالجة التفاف محمولة واختبارات حدودية، واجتاز CI على الالتزام المذكور.
- 2026-12-29: Native AOT conformance adapter (implemented, partial; verified): `nova-conformance --backend native` runs the shared 146-case fixture harness through a temporary C11-compiled executable. On PR CI run [52561970159](https://github.com/md1god/NOVA/actions/runs/52561970159), all Python 3.10/3.12/3.13 jobs passed 1,441 tests each (five optional checks skipped); each ran Interpreter 146/146, Python 146/146, WASM 102/146 (44 unsupported skips, 0 failures), and Native 95/146 (51 unsupported skips, 0 failures). `NativeUnsupported.unsupported_by_backend` ensures unsupported cases are skipped, not passed; checked overflow, divide-by-zero, and contract failures were matched as runtime errors. Both f64 oracle jobs passed on Ubuntu x64 and ARM64. The read-only audit [52561970836](https://github.com/md1god/NOVA/actions/runs/52561970836) passed actionlint and zizmor; Trivy reported no scan targets, so no complete dependency vulnerability scan is claimed. · اجتاز ربط AOT الأصلي المطابقة الجزئية، مع 95 حالة ناجحة و51 حالة غير مدعومة تم تخطيها بوضوح وصفر إخفاقات.

- 2026-12-29: Experimental WebAssembly build CLI: `nova-build` loads NOVA Text or Core Graph JSON, validates and lowers the selected graph through the existing WebAssembly backend, then atomically writes a `.wasm` artifact. Existing outputs are protected unless `--force` is explicit; unsupported backend features fail closed before an artifact is written. This exposes the existing restricted WASM backend as a build tool; it is not native code generation. Targeted tests passed in PR #411 across Python 3.10, 3.12, and 3.13; both x64 and ARM64 f64 oracle jobs passed. · اجتازت الاختبارات المطلوبة في PR #411 إصدارات Python الثلاثة ومرجعي x64 وARM64. · أداة بناء WebAssembly تجريبية: تقرأ `nova-build` ملفات NOVA Text أو Core Graph JSON، وتتحقق منها وتخفض الرسم عبر Backend WebAssembly الموجود، ثم تكتب ملف `.wasm` ذريًا. لا تستبدل الملفات الموجودة إلا مع `--force`، وترفض الميزات غير المدعومة قبل إنشاء الملف. هذه أداة بناء للجزء المحدود الحالي وليست مترجمًا إلى تعليمات Native.


- 2026-12-29: U2-1 NOVA Text grammar/language reference (design/spec): added `docs/NOVA-LANGUAGE.md` documenting the implemented v0.1 NOVA Text grammar, lowering, limits, and semantic boundary (parser vs validator), aligned with `src/nova/text.py`; added `tests/test_text_grammar.py` verifying documented limits/constructs/lowering and parsing real examples. No new execution model. · U2-1 مرجع قواعد/لغة NOVA Text (تصميم/مواصفة): إضافة `docs/NOVA-LANGUAGE.md` لتوثيق قواعد NOVA Text v0.1 المنفذة والخفض والحدود وحدود الدلالة، مع `tests/test_text_grammar.py` للتحقق من الحدود/التركيبات/الخفض والأمثلة الحقيقية. دون نموذج تنفيذ ثانٍ.
- 2026-12-29: U2-3 bounded runtime control flow (bounded slice complete; CI verified): `core.loop.fold` and `core.region.if` provide bounded scalar loops and lazy pure scalar conditionals with fail-closed iteration/work limits. `tests/test_control_flow.py` exercises interpreter/compiled-Python/WASM where Node is available, failure boundaries and receipt replay. PR #434 CI run 52590030253 passed Python 3.10/3.12/3.13 and f64 x64/ARM64. This does not claim functions, recursion, nested loops, effectful loop bodies or general concurrency.
- 2026-12-29: U2-6 NOVA Text lowering preservation (implemented subset; CI verified): `parse_text` emits the existing `nova.graph/0.1` Core graph; interpreter, compiled-Python and receipt verifier share the same semantics. `tests/test_text_lowering.py` checks operation registration/version, graph validation, execution and receipt parity. PR #434 CI run 52590030253 passed Python 3.10/3.12/3.13. General-purpose language completeness is not claimed.

- 2026-12-29: U2-5 language tooling (implemented, partial; merged): structural JSON-depth preflight before decoding, duplicate header/key rejection, bounded URI/document count and aggregate bytes, safe malformed content-change handling, and an 8,192 style-diagnostic cap with explicit truncation. The input-hardening CI run [52595721203](https://github.com/md1god/NOVA/actions/runs/52595721203) passed Python 3.10/3.12/3.13 and x64/ARM64 f64 oracles; the LSP-hardening follow-up was merged in PR #439. Workspace indexing, completion/refactoring, semantic tokens and debugger remain open.
- 2026-12-29: U3-1 memory-model decision (design/spec): compared ownership/borrowing, memory regions/arenas, reference counting, and tracing GC for NOVA; recommended deterministic ownership + explicit borrowing/scoped regions as core contract, explicit opt-in RC for acyclic sharing only, tracing GC excluded from core semantics. No runtime implementation (decision/spec only). · قرار نموذج الذاكرة U3-1 (تصميم/مواصفة): قورنت الملكية والاستعارة ومناطق الذاكرة/الساحات والعدّ المرجعي وجامع القمامة التتبعي لمتطلبات NOVA. والتوصية هي اعتماد الملكية الحتمية والاستعارة الصريحة والمناطق محددة النطاق في العقد الأساسي، مع إتاحة العدّ المرجعي اختياريًا لحالات المشاركة غير الدورية فقط، واستبعاد جامع القمامة التتبعي من الدلالات الأساسية. هذا قرار تصميمي بلا تنفيذ وقت تشغيل.
- 2026-12-29: U3-2 memory-safety contract model (design/spec + executable model): follow-up prevents inconsistent lifetime-state/borrow-count combinations and blocks end-borrow transitions from moved/dropped values, closing a model-level resurrection path. `tests/test_lifetimes.py` adds four regressions for state/count mismatch, resurrection prevention, mutable-borrow mismatch and bool/float counter rejection. This is not runtime enforcement; no interpreter borrow checker, arena/region allocator, RC or atomic runtime is claimed. · نموذج عقد U3-2: تمنع متابعة الإصلاح عدم اتساق حالات العمر وعدّادات الاستعارة، وتمنع إنهاء الاستعارة من إعادة قيمة منقولة أو محذوفة. أُضيفت ثلاثة اختبارات انحدار؛ ولا ندّعي وجود إنفاذ في وقت التشغيل.


- 2026-12-29: S2-3 browser PRNG stats parity (complete for browser verifier stats): web/nova-verify.mjs now replays permutation_test.corr/mean_diff/spearman, bootstrap_ci.mean/corr/mean_diff/median, and scan.corr.p/scan.spearman.p with Python-vs-browser receipt parity (deterministic SplitMix64, same work limits). WASM unchanged. · تكافؤ إحصاءات المولّد شبه العشوائي PRNG في متحقق المتصفح للمهمة S2-3 (مكتمل ضمن نطاق إحصاءات المتصفح): يعيد `web/nova-verify.mjs` تشغيل اختبارات التبديل للارتباط ومتوسط الفرق وسبيرمان، وفواصل الثقة Bootstrap للمتوسط والارتباط ومتوسط الفرق والوسيط، وقيم p الخاصة بمسح الارتباط وسبيرمان. وتتطابق الإيصالات بين Python والمتصفح باستخدام تدفق SplitMix64 الحتمي وحدود العمل نفسها؛ ولم يتغير دعم WASM في هذه الشريحة.

| Item · البند | Evidence · الدليل |
|---|---|
| U0-4 release/version, contribution, RFC, and evidence policies defined (policy docs + tests; no roadmap checkbox change). · U0-4: وُضعت سياسات الإصدار والترقيم والمساهمة وطلبات التغيير (RFC) والأدلة، وأُرفقت بها الوثائق والاختبارات؛ ولم يتغير أي مربع إنجاز في خارطة الطريق. | `docs/policies/release-versioning.md`, `docs/policies/contribution-rfc-evidence.md`, `tests/test_u0_4_policies.py`, `docs/changes/U0-4.md`, `README.md` |
| U0-3 compatibility baseline freeze (recorded): v0.1 behavior frozen as machine-readable conformance baseline (`conformance/compatibility-baseline/v0.1-baseline.json`, 146 cases: 69 valid/77 invalid) with per-case interpreter/python/wasm outcomes and recorded CI-equivalent run (unit tests + conformance 3 backends + reproducibility experiment + receipt/CLI/browser smoke). · تجميد خط أساس التوافق U0-3: تجميد سلوك v0.1 في سجل آلي لحالات المطابقة (146 حالة) مع نتائج كل حالة لكل منفذ وتشغيل مكافئ لـCI مسجّل. | `conformance/compatibility-baseline/v0.1-baseline.json`, `benchmarks/COMPATIBILITY-BASELINE.md`, `tests/test_compatibility_baseline.py`, `docs/changes/U0-3.md` |
| S3-2 File.Read hardening (partial): fail-closed coverage includes empty/NUL path, bool/oversized max_bytes, symlink scope root, and final/intermediate symlink swaps after path preflight; descriptor-relative no-follow opens prevent TOCTOU redirection on supported POSIX hosts, while unsupported hosts fail closed. File.Read is implemented/tested while Audio.Read + broader C8 scope/expiry wire format remain blocked. Registry/roadmap reconciled to partial (bundled with this real task PR). · تقوية S3-2 File.Read (جزئي): تغطية فشل-مغلق لمسار فارغ/NUL وmax_bytes غير صالح/فوق الحد وsymlink scope root؛ File.Read منفذ/مختبر وAudio.Read/C8 ما زالت محجوبة. | `tests/test_file_audio_effects.py`, `docs/changes/S3-2-FILE-READ-HARDENING.md`, `docs/orchestration/task-registry.json`, `docs/ROADMAP-PROGRESS.md` |
| S2-5 oracle calibration extension (partial): extended independent exact-Fisher oracle coverage for two-proportion power/MDE with a fixed grid (null/size, endpoints, signed seeds, MDE boundary/monotonicity checks). Finite grid only; S2-5 remains partial (broader calibration + WASM scope). · توسيع معايرة S2-5 (جزئي): توسيع تغطية oracle مستقل لحالات power/MDE (null/endpoint/boundary) مع فحص حدود MDE؛ شبكة محدودة فقط. | `tests/test_s2_5_power.py`, `docs/changes/S2-5-ORACLE-CALIBRATION.md` |
| S2-4 Explorer structural permutation conformance (partial): Python port (`src/nova/explorer_structural.py`) reproduces Explorer's FNV-1a/xorshift32/Fisher-Yates/BH structural permutation test and matches a synthetic fixture generated from Explorer's own JS (`tests/fixtures/explorer_structural_permutation_v1.json`); regeneration script `tools/generate_explorer_structural_fixture.mjs`. Finite synthetic fixture only; not wired as core NOVA op. · توافق اختبار التبديل البنيوي من Explorer (جزئي): منفذ Python يطابق خوارزمية Explorer ويتطابق مع fixture مُولّد من كود Explorer JS على حالة تركيبية محدودة؛ ليس عملية NOVA أساسية. | `src/nova/explorer_structural.py`, `tests/test_explorer_structural_conformance.py`, `tests/fixtures/explorer_structural_permutation_v1.json`, `tools/generate_explorer_structural_fixture.mjs`, `docs/changes/S2-4-EXPLORER-STRUCTURAL-CONFORMANCE.md` |
| S2-3 browser deterministic stats (partial slice): browser verifier replays `core.f64a.var.sample`/`std.sample`/`append`, `core.f64a.corr.pearson`, and `core.stats.cohens_d` with Python-vs-browser receipt parity on representative cases (including large-magnitude Pearson scaling). PRNG-dependent stats and WASM remain unsupported. · إحصاءات S2-3 الحتمية في المتصفح (شريحة جزئية): يعيد المتصفح تشغيل `core.f64a.var.sample`/`std.sample`/`append` و`core.f64a.corr.pearson` و`core.stats.cohens_d` مع تطابق إيصالات Python-vs-browser على حالات تمثيلية. تبقى إحصاءات PRNG وWASM غير مدعومة. | `web/nova-verify.mjs`, `tests/test_browser_verifier.py`, `docs/changes/S2-3-BROWSER-DET-STATS.md` |
| S2-1 auto-release execution-scope cleanup (partial slice): `execute_module`/`execute_module_compiled` accept opt-in `auto_release_capabilities=True` to release granted capabilities in deterministic order on success or error (original execution error wins). Default unchanged. · تنظيف نطاق التنفيذ في S2-1 (شريحة جزئية): `execute_module`/`execute_module_compiled` يدعمان `auto_release_capabilities=True` اختياريًا لتحرير القدرات بترتيب حتمي عند النجاح أو الخطأ (ويُحافظ على خطأ التنفيذ الأصلي). السلوك الافتراضي لم يتغير. | `src/nova/core.py`, `src/nova/pybackend.py`, `tests/test_auto_release.py`, `docs/changes/S2-1-AUTO-RELEASE.md` |

| S2-1 compiled-Python cancellation cleanup (partial, CI verified): `execute_module_compiled` was regression-tested with host cancellation and `auto_release_capabilities=True`; cancellation fails closed before Trace.Write, then the capability is closed/revoked. Cleanup remains opt-in, Python GC owns intermediate values, and Browser/WASM parity is not claimed. · تحقق تنظيف S2-1 عند إلغاء Python المترجمة: يُرفض التنفيذ قبل الأثر وتُغلق الصلاحية؛ لا يزال التنظيف اختياريًا وتكافؤ Browser/WASM غير مثبت. | `tests/test_auto_release.py`, `docs/changes/S2-1.md`; PR #434 CI 52590030253: 1467 tests passed on Python 3.10/3.12/3.13 (five optional skips), f64 oracles x64/ARM64 passed |
| S2-3 browser deterministic rank/Spearman parity (partial slice): browser verifier now replays `core.f64a.rank`, `core.f64a.corr.spearman`, `core.stats.scan.corr.r`, and `core.stats.scan.spearman.r` using exact-sum/f64 scaling consistent with Python corr setup; seeded Python-vs-browser receipt tests cover ties, negative/large-magnitude scaling, scan row-major columns, and invalid-input fail-closed cases. PRNG-dependent stats and WASM remain unsupported. · تكافؤ المتصفح لرتب/سبيرمان/مسح r في S2-3 (شريحة جزئية): يعيد المتصفح تشغيل `core.f64a.rank` و`core.f64a.corr.spearman` و`core.stats.scan.corr.r` و`core.stats.scan.spearman.r`؛ اختبارات Python-vs-browser تغطي التعادل والقيم السالبة/كبيرة المقدار والمسح وفشل المدخلات غير الصالحة. تبقى إحصاءات PRNG وWASM غير مدعومة. | `web/nova-verify.mjs`, `tests/test_browser_verifier.py`, `docs/changes/S2-3-BROWSER-RANK.md` |
| S2-5 browser parity (partial slice): browser verifier replays bounded seeded `core.stats.power.two_proportion` and `core.stats.mde.two_proportion` with the exact SplitMix64 stream, exact rational Fisher decisions against exact binary64 alpha, and 24-step common-random-numbers bisection; seeded Python-vs-browser edge-grid, invalid-input, and 5,000,000-work-unit replay-cap tests pass; WASM remains unsupported and S2-5 stays partial. · تكافؤ المتصفح لـS2-5 (شريحة جزئية): يعيد متحقق المتصفح تشغيل `core.stats.power.two_proportion` و`core.stats.mde.two_proportion` المبذورتين ومحدودتي العمل بتدفق SplitMix64 الدقيق وقرارات Fisher الكسرية الدقيقة مقابل alpha الثنائية الدقيقة والبحث الثنائي بأرقام عشوائية مشتركة؛ وتنجح اختبارات شبكة الحالات الحدية والمدخلات غير الصالحة وسقف إعادة التشغيل البالغ 5,000,000 وحدة عمل بين Python والمتصفح؛ ويبقى WASM غير داعم وS2-5 جزئيًا. | `web/nova-verify.mjs`, `tests/test_browser_verifier.py`, `tests/test_conformance_agreement.py`, `docs/changes/S2-5-BROWSER.md` |
| Final docs audit batch 9: README.md (1704 lines) and FINDINGS.md (876 lines) reviewed line-by-line; mangled Arabic placeholder text in recent audit-log entries restored to UTF-8; stale status statements corrected; no confirmed code bug; ledger pending 0. · تدقيق الوثائق الأخير الدفعة 9: مراجعة README.md وFINDINGS.md سطرًا بسطر، وإصلاح النص العربي المشوّه في سجلات التدقيق الأخيرة، وتصحيح عبارات الحالة المتقادمة؛ لا عيب مؤكد في الشيفرة؛ المعلّق في السجل 0. | `README.md`, `FINDINGS.md`, `docs/support-matrix.md`, `docs/FEATURE-STATUS.json`, `docs/audit/LEDGER.tsv`, `docs/changes/AUDIT-DOCS-9.md` |
| Audit remaining code/tests batch 12 (648 lines): 16 test modules 39 tests OK, JS sqrt oracle 140 inputs PASS, verify/verify_many exit 0, TOML parses. · تدقيق الدفعة 12 المتبقية (16 وحدة اختبار و39 اختبارًا ناجحة).
| Audit src/tests batch 11 (1438 lines): 23 test modules compile/run OK (87 tests). · تدقيق الدفعة 11 من src/tests (23 وحدة اختبار و87 اختبارًا).
| Audit src/tests batch 10 (1510 lines): 15 test modules compile/run OK (89 + 2 tests), explorer-archive.json parses, JS f64 oracle 2028 checks + sqrt 140 inputs PASS. · تدقيق الدفعة 10 من src/tests (15 وحدة اختبار و89+2 اختبارًا ومرجع f64 والجذر التربيعي).
| Audit docs/conformance/examples batch 7 (27 files, 1517 lines): JSON/schema parsed, 3 nova files load_module OK, 17 docs chunk-reviewed. No confirmed bug. · تدقيق الدفعة 7 من docs/conformance/examples (27 ملفًا) بلا عيب مؤكد.
| Audit docs/spec/bench/examples batch 6 (17 files, 1504 lines): wasm_collatz.py py_compile OK; stage2_holdout.nova load_module OK; 2 JSON parsed; 13 docs chunk-reviewed. No confirmed bug. · تدقيق الدفعة 6 من docs/spec/bench/examples (17 ملفًا) بلا عيب مؤكد.
| Audit docs/spec/security batch 5 (14 files, 1527 lines): quran-explore report.json parsed; 13 docs/spec/security md files chunk-reviewed. No confirmed bug. · تدقيق الدفعة 5 من docs/spec/security (14 ملفًا) بلا عيب مؤكد.
| Audit docs/spec/bench/examples batch 4 (10 files, 1560 lines): diabetes.nova load_module OK; bench.py py_compile OK; results JSON parsed; spec/docs chunk-reviewed. No confirmed bug. · تدقيق الدفعة 4 من docs/spec/bench/examples (10 ملفات) بلا عيب مؤكد.
| Audit docs/examples/bench batch 3 (8 files, 1630 lines): md chunk-reviewed; muqattaat/pooled NOVA load_module OK; limits_bench.py py_compile OK; parallel-status JSON parsed. No confirmed bug. · تدقيق الدفعة 3 من docs/examples/bench (8 ملفات) بلا عيب مؤكد.
| Audit docs/spec/examples batch 2 (8 files, 2268 lines): JSON parsed (feature-status/report/proof schema) and md chunk-reviewed (spec, roadmap, audit-baseline, journal, S4-2 design). No confirmed bug. · تدقيق الدفعة 2 من docs/spec/examples (8 ملفات) بلا عيب مؤكد.
| Audit docs/examples batch 1 (4 files, 2744 lines): ROADMAP-UNIVERSAL md/ar chunk-reviewed; task-registry.json parsed; stage1_discovery.nova loaded (1 graph). No confirmed bug. · تدقيق الدفعة 1 من docs/examples (4 ملفات) بلا عيب مؤكد.
| Audit receipts batch 5: verified 2 generated receipts (stage2_holdout 1889, iris 1248) via `nova.receipt.verify_receipt` (0 errors each); not line-read. · تدقيق دفعة الإيصالات 5: التحقق من إيصالين مولّدين (0 أخطاء لكل منهما).
| Audit receipts batch 4: verified generated receipt `examples/experiments/muqattaat/pooled.receipt.json` (4889 lines) via `nova.receipt.verify_receipt` (0 errors); not line-read. · تدقيق دفعة الإيصالات 4: التحقق من إيصال مولّد (0 أخطاء) دون قراءة سطرية.
| Audit receipts batch 3: verified generated receipt `examples/experiments/diabetes-scan/diabetes.receipt.json` (6697 lines) via `nova.receipt.verify_receipt` (0 errors); not line-read. · تدقيق دفعة الإيصالات 3: التحقق من إيصال مولّد (0 أخطاء) دون قراءة سطرية.
| Audit receipts batch 2: verified generated receipt `examples/experiments/muqattaat/muqattaat.receipt.json` (7280 lines) via `nova.receipt.verify_receipt` (0 errors); not line-read. · تدقيق دفعة الإيصالات 2: التحقق من إيصال مولّد (0 أخطاء) دون قراءة سطرية.
| Audit receipts batch 1: verified generated receipt `examples/experiments/quran-explore/stage1_discovery.receipt.json` (12710 lines) via `nova.receipt.verify_receipt` (0 errors); not line-read. · تدقيق دفعة الإيصالات 1: التحقق من إيصال مولّد (0 أخطاء) دون قراءة سطرية.
| U1-4 wiring/coverage slice (partial): wired op/structure shrinking into bool mismatch path; added bool not/and/or differential coverage; added malformed graph-node/output families. PR #322 merged `791e21e4` 2026-12-28T18:52:32Z (checks green). · شريحة U1-4 (ربط/تغطية) جزئية + دليل merge | `tests/test_differential_u1_4.py`, `tests/test_malformed_input_u1_4.py`, `docs/changes/U1-4.md` |
| U1-4 structure/op shrinking + malformed families (partial): deterministic `shrink_op_and_inputs` evidence test; malformed-input families added (invalid UTF-8 file, truncated .nova, wrong-structure, deep nesting). PR #319 merged `1b6ebc2d` 2026-12-28T18:08:18Z (checks green). · شريحة U1-4 shrinking للبنية/op + malformed families جزئية + دليل merge | `tests/test_differential_u1_4.py`, `tests/test_malformed_input_u1_4.py`, `docs/changes/U1-4.md` |
| U1-4 shrinking/coverage slice 2 (partial): list-input shrinking + i32 neg/abs/mod.checked boundary+seeded differential coverage; evidence tests only, no proof claim. PR #316 merged `5957f666` 2026-12-28T17:40:29Z (checks green). · شريحة U1-4 shrinking/تغطية 2 جزئية + دليل merge | `tests/test_differential_u1_4.py`, `docs/changes/U1-4.md` |
| U1-4 shrinking slice (partial): deterministic `shrink_input_dict` used for differential mismatch minimization; harness evidence test added (not proof). PR #312 merged `62f7f2f0` 2026-12-28T16:48:03Z (checks green). · شريحة U1-4 shrinking جزئية + دليل merge | `tests/test_differential_u1_4.py`, `docs/changes/U1-4.md` |
| U1-4 malformed-input (confirmed fix): `parse_text` accepted overflow float literals as `inf`; `load_module` accepted NaN/Infinity JSON numbers/constants. Both now rejected at parse/load boundary; seeded/boundary malformed-input tests added. PR #310 merged `ba7a98fe` 2026-12-28T16:29:46Z (checks green). · إصلاح U1-4 malformed-input + دليل merge | `src/nova/text.py`, `src/nova/core.py`, `tests/test_malformed_input_u1_4.py`, `docs/changes/U1-4.md` |
| Audit batch 24 (conformance fixtures): reviewed 12 more small pending conformance files line-by-line; no confirmed bug; ledger updated. · دفعة تدقيق 24 | `docs/audit/LEDGER.tsv` |
| Audit batch 23 (conformance fixtures): reviewed 12 more small pending conformance files line-by-line; no confirmed bug; ledger updated. · دفعة تدقيق 23 | `docs/audit/LEDGER.tsv` |
| Audit batch 22 (conformance fixtures): reviewed 12 more small pending conformance files line-by-line; no confirmed bug; ledger updated. · دفعة تدقيق 22 | `docs/audit/LEDGER.tsv` |
| Audit batch 21 (conformance fixtures): reviewed 12 more small pending invalid conformance files line-by-line; no confirmed bug; ledger updated. · دفعة تدقيق 21 | `docs/audit/LEDGER.tsv` |
| Audit batch 20 (conformance fixtures): reviewed 12 more small pending conformance files line-by-line; no confirmed bug; ledger updated. · دفعة تدقيق 20 | `docs/audit/LEDGER.tsv` |
| Audit batch 19 (conformance fixtures): reviewed 12 more small pending invalid conformance files line-by-line; no confirmed bug; ledger updated. · دفعة تدقيق 19 | `docs/audit/LEDGER.tsv` |
| Audit batch 18 (conformance fixtures): reviewed 12 more small pending conformance files line-by-line; no confirmed bug; ledger updated. · دفعة تدقيق 18 | `docs/audit/LEDGER.tsv` |
| Audit batch 17 (conformance fixtures): reviewed 12 more small pending conformance files line-by-line; no confirmed bug; ledger updated. · دفعة تدقيق 17 | `docs/audit/LEDGER.tsv` |
| Audit batch 16 (conformance fixtures): reviewed 12 more small pending invalid conformance files line-by-line; no confirmed bug; ledger updated. · دفعة تدقيق 16 | `docs/audit/LEDGER.tsv` |
| U1-4 u64 const malformed coverage: u64 const rejects negative/overflow/NaN/Inf/bool/float; boundaries accepted. Evidence only. · تغطية u64 const malformed | `tests/test_malformed_input_u1_4.py` |
| Audit batch 15 (conformance fixtures): reviewed 12 more small pending conformance files line-by-line; no confirmed bug; ledger updated. · دفعة تدقيق 15 | `docs/audit/LEDGER.tsv` |
| U1-4 u64 malformed-input coverage: u64 rejects negative/overflow/NaN/Inf/bool/float; boundaries accepted. Evidence only. · تغطية u64 malformed-input | `tests/test_malformed_input_u1_4.py` |
| Audit batch 14 (conformance fixtures): reviewed 12 more small pending conformance files line-by-line; no confirmed bug; ledger updated. · دفعة تدقيق 14 | `docs/audit/LEDGER.tsv` |
| U1-4 u64 differential coverage: added u64 checked arithmetic/comparison boundary+seeded differential cases (interpreter vs Python). Evidence only. · تغطية u64 التفاضلية | `tests/test_differential_u1_4.py`, `docs/changes/U1-4.md` |
| Audit batch 13 (conformance fixtures): reviewed 12 small pending conformance files line-by-line; no confirmed bug; ledger updated. · دفعة تدقيق 13 (fixtures conformance صغيرة) | `docs/audit/LEDGER.tsv` |
| S1-4 f64m conformance slice: added transpose/matmul valid+invalid conformance cases; conformance suite passes. WASM still outstanding. · شريحة conformance لـ S1-4 (f64m) | `conformance/valid/f64m-transpose-matmul.*`, `conformance/invalid/f64m-*.nova` |
| S4-6 optional receipt signing (owner-approved default): HMAC-SHA256 wrapper proves key possession for receipt digest only; not public authorship/identity/truth. Tests pass. · توقيع إيصالات S4-6 اختياري (تجريبي) | `src/nova/receipt.py`, `tests/test_receipt_signature_s4_6.py`, `docs/ROADMAP-PROGRESS.md` |
| S4-3 replay from archive to identical Finding: implementation + archive bridge tests pass (13). Marked DONE with evidence; not proof of truth/authorship. · S4-3 إعادة تشغيل من الأرشيف (دليل) | `src/nova/archive.py`, `tests/test_archive_bridge.py`, `docs/ROADMAP-PROGRESS.md` |
| S2-4 conformance target (owner-unblocked): JS-generated structural-permutation fixture + Python mirror produce identical numbers for same data/seed; test added. Evidence only, no textual-meaning claim. | `tests/fixtures/structural-permutation-reference.json`, `tools/explorer_structural_reference.py`, `tests/test_structural_permutation_s2_4.py` |
| S4-4 unblocked by owner approval (md1god, 2026-12-28): MDM1.org main already has receipt verify UI (mufassir.js + nova-runtime-client.js + nova-verify.mjs) showing verified/failed/unsupported; marked DONE with implementation evidence. S2-4 shared-fixture identical-number evidence was added separately (see S2-4 row above). | `Explorer/research/mufassir.js`, `Explorer/research/nova-runtime-client.js`, `Explorer/research/nova-verify.mjs`, `docs/ROADMAP-PROGRESS.md` |
| Audit batch 12 (1 file): `tools/autopilot.py` chunked line-by-line review. Confirmed issue fixed (failing test first, autopilot tests green): `discard_rejected()` drops all staged changes on non-policy rejection (checks/review), keeps violation-only salvage on policy rejection. | `tools/autopilot.py`, `tests/test_autopilot.py`, `docs/audit/LEDGER.tsv` |
| Audit batch 11 (12 files): tools/oracles/explorers line-by-line review; no confirmed bug found (`prune_superseded_dependabot.py` safety checks preserved). | `tools/*` (batch), `docs/audit/LEDGER.tsv` |
| Audit batch 10 (1 file): `web/nova-verify.mjs` chunked line-by-line re-audit after #305 chi-square fix; no confirmed bug found. S2-3 remains partial. | `web/nova-verify.mjs`, `docs/audit/LEDGER.tsv` |
| Audit batch 9 (10 files): workflows + dependabot/gitignore/license reviewed line-by-line; no confirmed bug; autopilot constraints preserved. | `.github/workflows/*`, `docs/audit/LEDGER.tsv` |
| Audit batch 8 (6 files): `__init__.py/errors.py/catalog.py/contracts.py/units.py/tensor.py` reviewed line-by-line. Small hardening: `NovaError.__repr__` includes code/category/message (test added). No other confirmed bug. | `src/nova/__init__.py`, `src/nova/errors.py`, `tests/test_contracts_ux_u0_4.py` |
| Audit batch 7 (6 files): `bytes.py/int64.py/uint64.py/cli.py/conformance.py/text.py` reviewed line-by-line; no confirmed bug. | `docs/audit/LEDGER.tsv` |
| U1-4 differential (partial, confirmed fix): WASM backend returned overflow/div-by-zero/precondition/iteration-limit as generic validation (`nova.validation.error`); fixed to preserve C6 code/category. Seeded+boundary differential tests added (interp vs Python/WASM/browser). | `src/nova/wasm.py`, `tests/test_differential_u1_4.py` |
| CLI: `--json` emits machine-readable C6 error JSON (code/category/message/payload/hint). | `src/nova/cli.py`, `src/nova/errors.py`, `tests/test_cli_json_errors.py` |
| Tooling: `tools/diff_guard.py` flags removed/weakened assertions/contracts/expected values in diffs; run before merge and justify hits. | `tools/diff_guard.py`, `tests/test_diff_guard.py` |
| S2-3 follow-up bug (confirmed/fixed): browser `chi_square` rejected valid very-small p-values due fixed Decimal scale; fixed with floating-decimal 120-sig-digit math and seeded Python-vs-browser regression. | `web/nova-verify.mjs`, `tests/test_browser_verifier_s2_3.py` |
| Audit batch 6 (1 file): `src/nova/numeric.py` reviewed line-by-line (f64/arrays/stats/matrix/PRNG/p-adjust/chi-square/power/mde); no confirmed bug. · دفعة تدقيق 6: مراجعة سطرية لـ numeric.py بدون bug مؤكد | `docs/audit/LEDGER.tsv`, `src/nova/numeric.py` |
| S2-3 partial: browser verifier now replays deterministic stats ops (`fisher_exact`, `chi_square`, `p_adjust.bonferroni/bh`, `confirm.bh`, `split.discovery/holdout`); permutation/bootstrap/scan-p stats remain unsupported in browser (power/MDE browser parity was added later in S2-5; see the new row above). · S2-3 جزئي: تحقق المتصفح يدعم ops إحصائية حتمية؛ باقي ops الإحصائية المعتمدة على PRNG (التبديل وbootstrap والمسح) ما زالت unsupported (أُضيف تكافؤ المتصفح للقدرة/MDE لاحقًا في S2-5). | `web/nova-verify.mjs`, `tests/test_browser_verifier.py` |
| Audit batch 5 (5 files): receipts/archive/evidence path reviewed (`json_limits`, `obs`, `receipt`, `archive`, `experiment`); no confirmed bug. Receipt/finding replay and digest/binding checks reviewed. · دفعة تدقيق 5: مراجعة مسار الإيصالات/الأرشيف/الأدلة بدون bug مؤكد | `docs/audit/LEDGER.tsv`, `src/nova/json_limits.py`, `src/nova/obs.py`, `src/nova/receipt.py`, `src/nova/archive.py`, `src/nova/experiment.py` |
| Audit batch 4 (2 files): `src/nova/pybackend.py`, `src/nova/wasm.py` reviewed line-by-line; no confirmed bug. Backends remain subset/bounds-limited by design. · دفعة تدقيق 4: مراجعة سطرية لخلفيات Python/WASM بدون bug مؤكد | `docs/audit/LEDGER.tsv`, `src/nova/pybackend.py`, `src/nova/wasm.py` |
| Audit batch 3 (3 files): `src/nova/core.py`, `src/nova/loops.py`, `src/nova/regions.py` reviewed line-by-line; no confirmed bug. · دفعة تدقيق 3: مراجعة سطرية لـ core/loops/regions بدون bug مؤكد | `docs/audit/LEDGER.tsv`, `src/nova/core.py`, `src/nova/loops.py`, `src/nova/regions.py` |
| Audit batch 2 (3 files): `web/nova-verify.mjs` (1228 lines) + web assets reviewed line-by-line; no confirmed bug. Verifier remains subset-only and fail-closed/unsupported for out-of-scope ops. · دفعة تدقيق 2: مراجعة سطرية لمحقق الويب بدون bug مؤكد | `docs/audit/LEDGER.tsv`, `web/nova-verify.mjs`, `web/style.css`, `web/sample-receipt.json` |
| Audit batch 1 (10 files): workflows + `tools/independent_verifier.py` + `web/index.html`/`web/app.js` reviewed line-by-line; no confirmed runtime bug. `repository-maintenance-trigger.yml` uses external reusable workflow pinned by SHA (trust boundary). · دفعة تدقيق 1: مراجعة سطرية بدون bug مؤكد؛ workflow خارجي مثبت بـ SHA | `docs/audit/LEDGER.tsv`, `.github/workflows/*`, `tools/independent_verifier.py`, `web/index.html`, `web/app.js` |
| S6-1 machine-readable operation catalog and experiment-proposal validation/replay (complete): catalog is generated from registered op signatures; proposals are accepted only after schema validation, real hypothesis-test declaration, and deterministic replay. With supplied raw `observations` NOVA recomputes p-values by executing the declared test (`p_values_recomputed=true`); without observations it replays derivation from supplied p-values only (`p_values_recomputed=false`). No model is called; no external data identity/authorship/pre-registration proof claimed · كتالوج عمليات S6-1 وسير تحقق/إعادة تشغيل مقترحات التجارب (مكتمل): عند توفير `observations` الخام يعيد NOVA حساب قيم p بتنفيذ الاختبار المصرّح به؛ وبدونها يكتفي بإعادة الاشتقاق من قيم p المورَّدة. بلا نموذج وبلا ادعاء هوية بيانات/مؤلف/تسجيل مسبق | `src/nova/catalog.py`, `tools/op_catalog.py`, `tests/test_operation_catalog.py`, `docs/changes/S6-1.md` |
| U1-3 operation passports (partial, CI verified): generated records cover 104 registered Core operations. Declared subsets: 104 validator/interpreter/Python, 95 browser, 44 executable WASM signatures, and 18 native C11. Passports include signatures, purity/effects, authority, determinism, type subsets and resource limits. CI run 52707770366 passed the required Python and x64/ARM64 oracle jobs; this remains a registry/support inventory, not proof of semantic equivalence. | `src/nova/core.py`, `src/nova/catalog.py`, `src/nova/wasm.py`, `src/nova/native.py`, `web/nova-verify.mjs`, `tools/generate_support_matrix.py`, `docs/operation-passports.json`, `tests/test_support_matrix_generation.py` |
| U6-1 C ABI (partial, CI verified): C11 v0.1 exports checked i32 add/div and u64 add/sub with fixed-width types, explicit status codes and caller-owned output pointers; Python ctypes verifies exact ABI version and range-checks before narrowing. CI run 52720701824 passed Python 3.10/3.12/3.13 and x64/ARM64 oracles; read-only audit 52720702578 passed. No full Core Graph ABI or cross-platform ABI claim. | `native/c/nova_abi.c`, `native/c/nova_abi.h`, `src/nova/ffi/c_abi.py`, `tests/test_ffi_c.py`, PR #456 |
| U9-1 platform abstraction (partial, CI verified): explicit digest-covered platform/backend descriptors and bounded capability declarations for Windows, macOS, Linux, iOS, Android and Web. CI run 52720349222 passed Python 3.10/3.12/3.13 and x64/ARM64 oracles; read-only audit 52720349674 passed. Descriptors report declarations only; no native renderer, permission system or device conformance. | `src/nova/platform.py`, `docs/decisions/platform-ui.md`, `tests/test_platform_abstraction.py`, PR #455 |
| U14-1 agent protocol (partial, CI verified): closed provider-neutral v0.1 envelope, exact-version negotiation, bounded duplicate-key-rejecting JSON decode, live Core catalog discovery and capability-manifest validation. CI run 52721008840 passed Python 3.10/3.12/3.13 and x64/ARM64 oracles; read-only audit 52721009236 passed. Digests do not authenticate peers; transport, signatures, grants and remote execution remain absent. | `src/nova/agent_protocol.py`, `schemas/agent/*`, `docs/spec/agent-protocol-0.1.md`, `tests/test_agent_protocol.py`, PR #454 |
| S0-2 exact-rules documentation and rule-pinning tests: `docs/S0-2-EXACT-RULES.md` matches implemented validation, control-flow, input-binding, budget, error, and serialization behavior; `tests/test_s0_2_exact_rules.py` pins each documented rule (36 tests, no runtime change) · توثيق قواعد S0-2 وتثبيتها باختبار لكل قاعدة | `docs/S0-2-EXACT-RULES.md`, `tests/test_s0_2_exact_rules.py`, `docs/changes/S0-2.md` |
| u64 checked casts, division-by-zero, and arithmetic-overflow errors now carry the taxonomy-defined `where` and `op` payload; regression coverage exercises the registered checked operation IDs and asserts code, category, and exact payload · استكمال حقول payload لأخطاء u64 وفق تصنيف الأخطاء | `src/nova/uint64.py`, `tests/test_u64.py`, PR #287 |
| Dependabot branch cleanup now preserves a ref if its current SHA differs from the candidate PR head or another open same-repository PR uses it; both ownership and SHA are rechecked after closing an eligible PR, with regression coverage for reuse and races · حماية فروع Dependabot المعاد استخدامها والتحقق مجددًا قبل الحذف | `tools/prune_superseded_dependabot.py`, `tests/test_dependabot_hygiene.py`, PR #288 |
| Autopilot task-registry IDs are now constrained to safe single path components (ASCII alphanumeric first and last, then alphanumeric/period/underscore/hyphen, max 64 chars); absolute POSIX/Windows paths, separators, NUL, Windows device names, trailing dots, and oversized IDs are rejected before worktree or change-note path construction · منع اجتياز المسارات عبر معرّفات مهام autopilot | `tools/autopilot.py`, `tests/test_autopilot.py` |
| Contract proof now shares its visited `(node, polarity)` set across all `requires` roots in one graph, so common subexpressions are not re-walked once per precondition. A regression asserts one application for a shared input-vs-constant constraint referenced by 64 distinct roots · مشاركة سجل الزيارات بين جميع الشروط المسبقة لتجنب إعادة معالجة العقد المشتركة | `src/nova/contracts.py`, `tests/test_contract_proof.py` |
| Contract proof precondition extraction now uses an iterative, visited `(node, polarity)` DAG walk instead of recursion; this avoids interpreter recursion failure on deeply nested valid boolean preconditions and prevents exponential re-expansion of shared boolean subgraphs. Regressions cover 1,200 NOT nodes and an 80-level shared AND DAG · تحويل استخراج قيود العقود إلى اجتياز تكراري مع منع تكرار زيارة عقد DAG | `src/nova/contracts.py`, `tests/test_contract_proof.py` |
| Scheduled janitor cancels only superseded or orphaned `tests.yml` runs; it never enumerates or cancels `autopilot.yml` runs. Autopilot retains `cancel-in-progress: false` and both explicit opt-ins · منظّف الاختبارات لا يلغي تشغيلات الطيار الآلي مطلقاً | `.github/workflows/drain-stale-tests.yml`, `.github/workflows/autopilot.yml`, `tests/test_autopilot_workflow_gate.py` |
| `Dimension` now stores exponents behind a read-only mapping; the shared immutable base rejects deletion with `AttributeError` rather than leaking `TypeError`. Regression checks protect hash/equality stability and deletion behavior for Dimension, Quantity, and Measurement · حماية ثبات الأبعاد والوحدات من تعديل القاموس الداخلي أو حذف الخصائص | `src/nova/units.py`, `tests/test_units.py` |
| External-provider autopilot remains enabled and hourly scheduled. At the 2026-12-30 check, run [#52](https://github.com/md1god/NOVA/actions/runs/52785816377) had validated the full 128-task manifest and was still in progress; current-main CI [52785816467](https://github.com/md1god/NOVA/actions/runs/52785816467) and maintenance/security audit [52785817019](https://github.com/md1god/NOVA/actions/runs/52785817019) passed. Manifest validation is not task completion. · ما زال Autopilot مفعّلًا ومجدولًا كل ساعة. عند تحقق 2026-12-30، كان التشغيل #52 قد تحقق من ملف المهام الـ128 كاملًا ولا يزال جاريًا؛ واجتاز CI على main والتدقيق الأمني. لا يعني التحقق من الملف اكتمال تنفيذ المهام. | `.github/workflows/autopilot.yml`, `tools/autopilot.py`, [run #52](https://github.com/md1god/NOVA/actions/runs/52785816377) |
| Finding validation now compares recomputed corrected p-values exactly in binary64; the former absolute 1e-12 tolerance could accept a value just above alpha as equal to alpha and incorrectly validate a supported finding. Regression covers the boundary and preserves an exact-alpha positive case · منع تغيير تصنيف الدلالة الإحصائية عبر سماحية تقريبية | `src/nova/experiment.py`, `tests/test_experiment.py` |
| Invalid filesystem path probes are normalized across `load_module(Path)`, `nova.cli`, `nova.conformance`, and `nova.contracts`; inline JSON bypasses filename probing so large valid module text is not rejected as an overlong path. Regression tests cover NUL and mocked `ValueError` path failures · توحيد أخطاء مسارات الملفات غير الصالحة وحماية JSON المضمن الكبير | `src/nova/core.py`, `src/nova/cli.py`, `src/nova/conformance.py`, related tests |
| Direct execution of test modules now defines all test classes before `unittest.main()`: ten modules were corrected, and a regression test scans every `tests/test_*.py` module for definitions after its entry-point guard · إصلاح ترتيب نقطة تشغيل الاختبارات في عشرة ملفات وإضافة اختبار يمنع تكرار المشكلة | `tests/test_browser_verifier.py`, `tests/test_budget.py`, `tests/test_core.py`, `tests/test_effects.py`, `tests/test_i64.py`, `tests/test_numeric.py`, `tests/test_receipt.py`, `tests/test_spearman.py`, `tests/test_stats_reference_oracle.py`, `tests/test_text.py`, `tests/test_unittest_entrypoint_order.py` |
| Threat model reconciled with current runtime: documents receipt v0.3's narrow `Trace.Write` assumption boundary and the browser verifier's bounded `dot`/matrix operations; regression tests guard both claims · تحديث نموذج التهديد ليتوافق مع حدود الإيصالات وعمليات المتصفح الحالية | `docs/THREAT_MODEL.md`, `tests/test_threat_model_doc.py` |
| Inline module loading treats invalid filesystem path probes (including embedded NUL bytes) as a failed path candidate and reports the JSON parser's NOVA error instead of leaking a raw ValueError · تحويل فشل فحص المسار غير الصالح إلى خطأ NOVA منظم عند تحميل JSON مضمن | `src/nova/core.py`, `tests/test_core.py` |
| Browser verifier `core.f64a.dot`: validates equal-length `f64[]` operands, rejects non-finite products, and replays the exact sum of rounded products under the existing fail-closed magnitude guard; bounded matrix transpose/matmul also enforce array-cell and work limits; verified by full CI run 52068832846 · دعم dot ومصفوفات bounded في متحقق المتصفح | `web/nova-verify.mjs`, `tests/test_browser_arrays.py` |
| Archive graph-binding path tokens cap identifier keys at 256 characters (matching the tensor extraction contract); the same bound applies to receipt-result path tokens. Regression uses a real archive record with a 257-character key; verified by full CI run 52068832846 · تحديد طول مفاتيح مسارات الأرشيف والنتائج بـ256 حرفًا | `src/nova/archive.py`, `tests/test_archive_bridge.py` |
| Rank-based tools `core.f64a.rank`, `core.f64a.corr.spearman`, `core.stats.permutation_test.spearman` (ties by mean rank; matches SciPy exactly on a tied example) · أدوات الرتب | `tests/test_spearman.py`, conformance `spearman-ties`, `spearman-length-mismatch` |
| Categorical 2x2 statistics: `core.stats.fisher_exact` (exact two-sided probability<=observed, fail-closed on binary64 underflow), `core.stats.chi_square` (Pearson df=1 upper-tail p-value via portable Decimal Q(1/2,x), no libm transcendental calls, fail-closed on underflow), and `core.stats.bootstrap_ci.median` (deterministic SplitMix64 percentile bootstrap with overflow-safe midpoint). Interpreter/Python support; browser replays `fisher_exact` and `chi_square`; WASM remains unsupported. Independent stdlib-only oracle uses Fraction/Decimal/SplitMix64 (PR #171, 44 tests). S2-3 remains partial. · اختبارات إحصائية 2x2: فيشر وكاي-تربيع وbootstrap للوسيط؛ المفسّر وPython يدعمانها، والمتصفح يعيد تشغيل fisher_exact وchi_square، وWASM غير مدعوم. المرجع المستقل يستخدم مكتبات Python القياسية. | `tests/test_stats_fisher_exact.py`, `tests/test_stats_chi_square.py`, `tests/test_stats_median_bootstrap.py`, `tests/test_stats_reference_oracle.py`, conformance `categorical-2x2`, `fisher-negative-count` |
| Rank-correlation scan `core.stats.scan.spearman.r|p` (matches SciPy Spearman on the example; columns equal single tests) · مسح بارتباط الرتب | `tests/test_spearman.py`, conformance `scan-spearman-family`, `scan-spearman-matrix-shape` |
| Bootstrap intervals for effect sizes `core.stats.bootstrap_ci.corr` and `.mean_diff` (equal to an independent re-implementation of SplitMix64 + percentile rule) · فترات ثقة لأحجام الأثر | `tests/test_bootstrap_effects.py`, conformance `bootstrap-effect-intervals`, `bootstrap-corr-constant` |
| `adjusted_only`: static check that no output carries an unadjusted p-value · انضباط تعدد الاختبارات | `tests/test_adjusted.py`, conformance `adjusted-only-ok`, `adjusted-only-raw-p`, `adjusted-only-derived-raw-p`; scope and limits in spec §18 |
| Candidate-family scan `core.stats.scan.corr.r|p` (family size explicit, work bounded, column results identical to single tests) · مسح عائلة مرشّحين | `tests/test_scan.py`, conformance `scan-corr-family`, `scan-matrix-shape` |
| Discovery confirmation operation `core.stats.confirm.bh` (BH on discovery, Bonferroni plus same-sign on holdout) · عملية التأكيد | `tests/test_confirm.py`, conformance `confirm-bh-family`, `confirm-bh-length-mismatch` |
| Discovery/holdout split as a language operation (`core.stats.split.*`), so search and confirmation live in one replayable receipt · التقسيم اكتشاف/تحقق كعملية في اللغة | `tests/test_split.py`, conformance `split-discovery-holdout`, `split-too-small` |
| Interpreter execution budget (steps, work units, result cells), fails closed; loop body iterations are limited by the remaining cells and body results do not accumulate across iterations · ميزانية تنفيذ للمفسّر (الخطوات ووحدات العمل وخلايا النتائج)، تفشّل دائمًا؛ وكل تكرار لجسم الحلقة محدود بالخلايا المتبقية ولا تتراكم نتائج الجسم عبر التكرارات | `tests/test_budget.py`; interpreter only |
| Partial loop-state updates: a body must return `continue`, but may omit `next_<state>` for unchanged variables; omitted state is carried forward consistently by Python, browser, and WASM executors · تحديث جزئي لحالة الحلقة: يجب إخراج `continue` ويمكن حذف `next_<state>` للمتغيرات غير المتغيرة؛ وتحتفظ بقيمتها في منفذات Python والمتصفح وWASM | `src/nova/loops.py`, `src/nova/wasm.py`, `web/nova-verify.mjs`, `tests/test_loops.py`, `tests/test_wasm.py` |
| Experimental lazy conditional regions `core.region.if`: validates both pure scalar branches and executes only the selected branch in the reference interpreter, Python backend, browser verifier, and partial WASM backend; WASM supports pure `bool`/`i32`/`i64` branches, including nesting and branches in bounded loop bodies; nesting is limited to 16 levels and recursive graph-reference cycles are rejected · مناطق شرطية تجريبية كسولة: يتحقق المدقق من الفرعين الخالصين وينفذ المختار فقط في المفسّر وPython والمتصفح وWASM جزئيًا؛ يدعم WASM فروع `bool` و`i32` و`i64` الخالصة، بما فيها التداخل والشروط داخل أجسام الحلقات المحدودة؛ الحد 16 مستوى وتُرفض دورات المراجع | `src/nova/regions.py`, `src/nova/core.py`, `src/nova/pybackend.py`, `src/nova/wasm.py`, `src/nova/text.py`, `web/nova-verify.mjs`, `tests/test_regions.py`, `tests/test_wasm.py`, `examples/conditional_region.nova`, `examples/nested_conditional_region.nova` |
| Bounded region-graph analysis: graph-count, per-graph node, and total-node limits are enforced before conditional nesting/cycle traversal; a regression verifies the size-limit error takes precedence over a cycle in an over-limit graph · فحص مراجع المناطق بحدود: تُطبّق حدود عدد الرسوم وعقد كل رسم وإجمالي العقد قبل فحص التداخل والدورات؛ واختبار انحدار يثبت أولوية رفض الحجم الزائد على اكتشاف الدورة | `src/nova/core.py`, `src/nova/regions.py`, `tests/test_regions.py` |
| Typed graph IR, validator, interpreter, NOVA Text, capabilities, limits · التمثيل والمدقّق والمفسّر والصياغة النصية | `src/nova/`, `tests/`, `conformance/` |
| `f64`, `f64[]`, exact sums, SplitMix64 RNG with reference vectors · الأعداد العلمية والمولّد العشوائي المحدد | spec §14, `tests/test_numeric.py` |
| Seeded permutation tests, BH/Bonferroni, Cohen's d, bootstrap CI · اختبارات التبديل وتصحيح p وحجم الأثر وbootstrap | spec §14, §17, `tests/test_numeric.py`, `tests/test_bootstrap.py` |
| Receipts (SHA-256) replayed on two backends; closed top-level receipt schema · إيصالات قابلة لإعادة التشغيل على تنفيذين؛ schema الإيصال العلوي المغلق | `src/nova/receipt.py`, `tests/` |
| Receipts v0.3 trusted-base metadata and explicit effect assumptions: digest-covered `trustedBase` (validator/numeric-kernel/runtime identities) and exact per-step `assumptions` for `core.i32.trace` (`trace.write` host-grant assumption), with optional contracts; Python and browser verifiers enforce the schema and replay the trace subset as identity under the assumption; `0.1`/`0.2` unchanged; not proof of host honesty · إيصالات v0.3: هوية قاعدة الثقة وافتراضات الأثر | `src/nova/receipt.py`, `web/nova-verify.mjs`, `tests/test_receipt.py` (`TrustedBaseReceiptTests`) |
| Run-time contracts `require`/`ensure` · العقود أثناء التشغيل | spec §16, `tests/test_contracts.py` |
| Contract report and restricted static analysis · تقرير العقود والتحليل الساكن المحدود | `src/nova/contracts.py`, `tests/test_contract_report.py`; `tests/test_contract_proof.py` covers 11 cases across `proven`, `disproven`, `unproved`, and `vacuous` results. This is a sound but incomplete abstract interpreter for direct input-vs-constant `bool`/`i32` contracts, not a general theorem prover. |
| Browser verifier (no server), including `f64[]` `len`/`get`/`dot`/`sum`/`mean`/`min`/`max` and bounded matrix transpose/matmul · متحقق المتصفح بلا خادم، ويدعم عمليات المصفوفات والمصفوفات الثنائية المحدودة | `web/nova-verify.mjs`, `tests/test_browser_arrays.py` |
| Seeded property laws for all 44 operations registered in `nova.numeric.NUM_OPS` (algebraic identities, interval bounds, symmetry/antisymmetry, permutation invariance, interval/ordering invariants, deterministic resampling, p-value resolution, split partition completeness) · قوانين خصائص مبذورة لجميع العمليات العددية الـ44 | `tests/test_numeric_properties.py` (22 tests, including a coverage guard that fails when a registered operation has no mapped property law); finite sampled evidence, not formal proof. |
| Worked finite-range identity examples: `examples/odd_square_identity.nova` checks 1+3+...+(2k-1)=k^2 and `examples/gauss_sum_identity.nova` checks 1+2+...+k=k(k+1)/2 for k=1..10000 with `core.loop.fold`, `i64`, and `ensure`; receipts replay, and a mutated relation is refuted in each test · مثالان عمليان لتحقق هويات على مدى محدود | `examples/odd_square_identity.nova`, `examples/gauss_sum_identity.nova`, `tests/test_finite_identity_examples.py` (4 tests; finite range only, not a proof for all k) |

## Queued, not implemented · في الطابور وليس منفّذًا

(2026-12-26) the 111 open items of the universal roadmap are autopilot tasks `U0-1` … `U18-6`; none is complete yet, and each is ticked only from a change note with `STATUS: complete` and evidence. · البنود الـ111 المفتوحة في الخارطة الشاملة صارت مهام للـautopilot؛ لم يكتمل أيٌّ منها بعد، ولا يُعلَّم إلا من ملاحظة تغيير فيها `STATUS: complete` مع دليل.

(2026-12-29) U2-7 refinement value types implemented as a partial host-side primitive: bounded integer intervals over u8/i32/i64/u64, checked construction, C6 validation errors and deterministic registry. Core Graph/NOVA Text integration and cross-backend enforcement remain open; CI for this branch is pending. U3-7 service effects and U8-6 incremental verification remain queued. · نُفذت أنواع U2-7 المقيدة جزئيًا كبدائيات على حدود المضيف؛ وما زال دمج Core/Text وتكافؤ الخلفيات مفتوحًا، وCI معلق. تبقى U3-7 وU8-6 في الطابور.

(2026-12-31) U2-7 follow-up: refinement ranges now exist in NOVA Text (`input month: i32 in 1..12 as Month`), the validator and the interpreter (ingress check, typed `invalid_input`). Python, WASM and native backends and the browser verifier explicitly refuse refined modules; no backend enforces them. Still partial. · أصبحت المجالات المقيدة في صياغة NOVA Text والمدقق والمفسر؛ ومنافذ Python وWASM وnative ومدقق المتصفح ترفضها صراحة ولا يطبقها أي منفذ. تبقى جزئية.

(2026-12-31) U2-7: compiled Python backend now enforces refinement ranges identically to the interpreter; only WASM/native reject them. · منفذ Python المترجم يطبّق المجالات المقيدة كالمفسر؛ وWASM/native فقط يرفضانها.

(2026-12-31) U2-7 review after #514: two definitions of one refinement name were accepted and `refinement: null` passed the interpreter; both now fail validation, and U2-7 is marked complete with its recorded limits. · قُبل تعريفان لنفس الاسم وقُبلت القيمة `null`؛ كلاهما مرفوض الآن، وسُجلت U2-7 مكتملة مع حدودها.

(2026-12-31) S2-1: failed runs kept intermediate values alive through traceback frames; they are now cleared. Resource scope, effect report and atomic write added. · كانت القيم الوسيطة تبقى بعد فشل التشغيل؛ صارت تُحرَّر، وأضيف نطاق الموارد وتقرير الآثار والكتابة الذرّية.

(2026-12-31) X-3: the six reserved operations are registered in Core; `tensor` is run-time only and unsupported backends reject it. · سُجلت العمليات الست في Core وترفضها المنافذ غير الداعمة.

## Rattle research · أبحاث Rattle

Reviewed the primary [Anthropic Rattle repository](https://github.com/anthropics/rattle) on 2026-12-24. The useful design lessons for NOVA are proof-oriented function contracts, explicit proof obligations over an intermediate representation, independently checked lowering stages, and a documented trusted base. Rattle is a research preview, not maintained or accepting contributions, and its own README warns that it is unaudited and has known gaps. NOVA records these as research inputs only; no Rattle proof capability, compiler guarantee, or AnTT dependency is claimed. See `docs/LANGUAGE-RESEARCH-MATRIX.md`.

## Verified · متحقَّق

| Claim · الادعاء | How · بماذا |
| Native C11 conformance adapter: 95/146 fixtures passed, 51 unsupported skipped, 0 failed; interpreter/Python 146/146; WASM 102/146 with 44 unsupported skips; 1,441 tests passed on Python 3.10/3.12/3.13 (five optional skips). Unsupported cases are never counted as passes. · مطابقة AOT الأصلية الجزئية نجحت في 95 حالة، وتخطّت 51 خارج النطاق، بلا إخفاقات | [52561970159](https://github.com/md1god/NOVA/actions/runs/52561970159), head `0b49c72c8f3b2bbf6d8b96a785c1210ac9d617fc`; logs for all Python jobs |
|---|---|
| Restricted Native AOT bootstrap: Python 3.10/3.12/3.13 each passed 1,434 unit tests (five optional SciPy/NumPy checks skipped); interpreter/Python conformance 146/146 each; WASM 102/146 with 44 unsupported and 0 failed; x64 and ARM64 f64 oracle jobs passed. The f64 oracle does **not** indicate native f64 support. · اجتاز AOT الأصلي المحدود الاختبارات على الإصدارات والمعماريات المذكورة، مع بقاء دعم f64 الأصلي خارج النطاق | [PR #413 CI run 52553473423](https://github.com/md1god/NOVA/actions/runs/52553473423), code commit `c1acb2c6b7c83f2a4b5fdee564f54e6bc864d6ce`; `tests/test_native.py` |
| PR #413 read-only security audit: `actionlint`, `zizmor`, and Trivy secret scanning succeeded; no secrets were detected. Trivy vulnerability/misconfiguration scanners reported no supported files, so this is **not** evidence of a complete dependency or configuration vulnerability scan. · نجحت فحوص workflow والأسرار، لكن فاحص الثغرات/التهيئة لم يجد ملفات مدعومة ولا يُعد ذلك مسحًا كاملاً | [Repository maintenance run 52553473931](https://github.com/md1god/NOVA/actions/runs/52553473931); Trivy job log |
| Inline module path probe containing actual NUL bytes now yields structured `NovaError`; full PR CI passed 1,132 tests on Python 3.10/3.12/3.13, interpreter/Python conformance 140/140, WASM 97 supported + 43 explicitly unsupported + 0 failed, and reproducibility 20/20 correct/reproduced/tamper-rejected · تحميل النص ذي محارف NUL يعيد خطأ NOVA منظمًا | [PR #266 CI run 52069252071](https://github.com/md1god/NOVA/actions/runs/52069252071); logs for all three Python jobs |
| Latest fully green `main` CI before the inline-path NUL fix: 1,131 unit tests on each of Python 3.10/3.12/3.13; interpreter and Python conformance 140/140; WASM 97/140 supported, 43 explicitly unsupported/skipped, 0 failed; reproducibility 20/20 correct, 20/20 receipts reproduced, 20/20 tampered results rejected · أحدث CI ناجح بالكامل قبل إصلاح مسار NUL | [CI run 52068832846](https://github.com/md1god/NOVA/actions/runs/52068832846); logs for all three Python jobs |
| Cohen's d and Pearson r equal SciPy's (~1e-15) · حجم الأثر وارتباط بيرسون يطابقان SciPy | `tests/test_iris_experiment.py` |
| Permutation p-value equals an independently written reference, exactly · قيمة p تطابق تنفيذًا مرجعيًا مستقلًا تمامًا | `tests/test_numeric.py` |
| Null p-values and bootstrap coverage are calibrated (simulation) · معايرة p والتغطية بالمحاكاة | `tests/test_numeric.py`, `tests/test_bootstrap.py` |
| Committed receipts replay on both backends; tampering is detected · الإيصالات المحفوظة تُعاد وأي تعديل يُكتشف | `tests/test_iris_experiment.py`, `tests/test_quran_explore.py` |
| Python validator rejects unknown fields and a non-integer `version`, closing two disagreements with the browser verifier · المدقّق يرفض الحقول المجهولة و`version` غير العددي | `tests/test_verifier_agreement.py` |
| On the conformance corpus the browser verifier never contradicts Python: 31 valid receipts verified, 13 unsupported, no invalid case accepted (cases needing grants or rejected by the parser are not covered) · مدقق المتصفح لا يناقض بايثون على حالات المطابقة المفحوصة | `tests/test_conformance_agreement.py` |

- 2026-12-30: U0-2 reconciliation checkpoint at `43f94d66` (PR #442) recorded the earlier preflight-only S1-4 state; that checkpoint predates the later WASM transpose integration recorded below. U3-2 borrow-state model hardening was CI-verified (1,484 tests on Python 3.10/3.12/3.13, f64 x64/ARM64, security audit and GitGuardian). U2-3/U2-5/U2-6/U2-7 and S3-2 evidence are recorded with explicit partial-scope limits. This does not claim the full roadmap ledger refresh is complete.


## Discovered · مكتشَف

**No new scientific discovery has been established so far. · لم يثبت حتى الآن أي اكتشاف علمي جديد.**
Results below are what the pipeline found; most re-derive known facts.

| Experiment · التجربة | Outcome · النتيجة | Status · الحالة |
|---|---|---|
| Iris, 4 pre-registered tests (`examples/experiments/iris.nova`) | All 4 features differ between setosa and versicolor (BH q = 0.0001, the permutation floor); d from -7.9 to +1.9 | Known fact, pipeline check · حقيقة معروفة |
| Diabetes progression, 10 features, split/scan/confirm in one program (`examples/experiments/diabetes-scan/`) | 8 selected on discovery, 6 confirmed on holdout (bmi, bp, s3, s4, s5, s6); Pearson r matches SciPy to 2.2e-16 with an independent split re-implementation | Known associations; pipeline demonstration, **not** a new result and does not close roadmap 4g |
| Quran suras, exploratory, 130 tests, discovery/holdout split (`examples/experiments/quran-explore/`) | 16 candidates, 4 confirmed on the holdout: Medinan verses are longer (d ≈ +1.9); longer suras come earlier (r ≈ -0.82); verses shorten later in the mushaf (r ≈ -0.65); letter م declines with sura order (r ≈ -0.33, marginal) | First three known; see Rejected for the fourth |
| Muqatta'at lead search, 12 testable opening letters, 3 variants, BH (`examples/experiments/muqattaat/`) | **No lead**: no letter passes in any variant (smallest q = 0.93). Low power for letters opening only 2-4 suras; ك and ن untestable (1 sura each) | Null result · نتيجة صفرية: لا خيط |
| Muqatta'at pooled test, 29 opening suras vs decoy letter sets (`examples/experiments/muqattaat/`) | Not significant under the pre-fixed rule (BH q 0.16-0.18); all three measures lean the same way (d ≈ +0.3 to +0.4), presence at median p = 0.052. A faint consistent direction, **not a finding**; cannot be tested further on one text | Inconclusive · غير حاسم |

## Rejected · مرفوض

| Candidate · المرشح | Why · السبب |
|---|---|
| 12 of 16 discovery candidates (letters ظ, ه, ش, ر, و ...) | Did not replicate on the untouched holdout half · لم تتكرر على النصف المحجوز |
| Letter م frequency vs sura order | Mostly explained by sura size and verse length: partial r = -0.16, p = 0.094 after controls (`mim_followup.json`) · يتبخر بعد ضبط حجم السورة وطول الآية |

## Not established · لم يثبت

- A new, publishable scientific result. This needs an original question and original data. · نتيجة علمية جديدة تحتاج سؤالًا وبيانات أصلية.
- A general-purpose formal proof system, proof-carrying compiler, or machine-code correctness guarantee. A small `nova.propositional-kernel/0.1` checker now checks a closed propositional derivation relative to explicit assumptions only; it does not connect the derivation to NOVA execution semantics. The restricted `nova.contracts` abstract interpreter proves only a small `bool`/`i32` fragment and leaves everything else `unproved`. · نظام إثبات رسمي أو مدقق براهين أو مترجم يحمل إثباتًا أو ضمان صحة للشيفرة الثنائية؛ وثيقة شهادات الإثبات ما زالت تصميمًا فقط، والعقود والإيصالات والاختبارات واتفاق المنفذات ليست براهين رسمية. والمفسّر المجرّد المحدود في `nova.contracts` يثبت جزءًا صغيرًا من `bool`/`i32` فقط ويترك ما عداه `unproved`.
- Any speed or size advantage of NOVA. · أي أفضلية في السرعة أو الحجم.
- That receipts prove a hypothesis: they prove only that a computation is reproducible. · أن الإيصالات تثبت فرضية؛ هي تثبت قابلية إعادة الإنتاج فقط.

## Engineering verification gaps · فجوات التحقق الهندسي

| Finding · الفجوة | Evidence and boundary · الدليل والحدود |
|---|---|
| Scalar `f64` cross-runtime portability evidence · أدلة نقل `f64` بين بيئات التشغيل | Finite differential evidence now covers `f64.sqrt` (140 Decimal-derived vectors) and scalar arithmetic/comparisons/negation/absolute value (169 exact-rational input pairs, 2,028 JavaScript checks), exercised on Ubuntu x64/ARM64 per commit and macOS ARM64 in a scheduled/manual workflow. This remains **finite evidence, not an exhaustive proof** over all binary64 inputs or platforms; composite `f64[]`/statistical oracles remain open. See [baseline audit §13](docs/AUDIT-BASELINE.md#13-numeric-portability-review--square-root-evidence-gap) and [the oracle findings](FINDINGS.md#independent-binary64-square-root-oracle--مرجع-مستقل-للجذر-التربيعي-binary64). · تغطي أدلة تفاضلية محدودة الآن `f64.sqrt` (140 متجهًا من مرجع `Decimal`) والحساب والمقارنات والنفي والقيمة المطلقة (169 زوج مدخلات كسريًا، 2028 فحصًا في JavaScript)، وتُجرَّب على Ubuntu x64/ARM64 لكل التزام وعلى macOS ARM64 في Workflow مجدول/يدوي. تبقى **أدلة محدودة لا برهانًا شاملًا** لكل مدخلات binary64 أو المنصات؛ وتبقى مراجع `f64[]` والإحصاء مفتوحة. راجع [التدقيق §13](docs/AUDIT-BASELINE.md#13-numeric-portability-review--square-root-evidence-gap) و[نتائج المرجع](FINDINGS.md#independent-binary64-square-root-oracle--مرجع-مستقل-للجذر-التربيعي-binary64). |


## SMT-LIB export, solver budgets, and DOM import schema

- **Discovered:** SMT-LIB interpolation accepted arbitrary text, Z3 calls lacked a solver timeout, and DOM capability/result validation was too broad or incomplete.
- **Implemented (verification pending):** PR #682 restricts export inputs to safe atoms, sets a 5-second solver timeout, constrains div/mod to non-zero divisors, validates solver executable provenance, and allow-lists DOM capabilities and both signature sides.
- **Evidence status:** Exact-head CI remains pending; optional Z3 tests can be skipped when the dependency is unavailable.

## Validator scalability · قابلية توسع المدقق

**Finding and correction:** effect-order validation previously retained a transitive-ancestor integer bitset for every node, even when a graph had no effectful operations. For a dependency chain of `V` nodes, the total retained ancestor bits grow as `V(V-1)/2`, giving quadratic memory growth. At the configured 100,000-node per-graph limit, the bit payload alone can approach 625,000,000 bytes (about 596 MiB), excluding Python object overhead.

The validator now propagates only the latest ancestor position for each distinct effect kind. Its effect-order analysis is `O(VK + EK)` time and `O(VK)` auxiliary storage, where `E` is the dependency-edge count and `K` is the number of distinct effect kinds. The ordering rule is preserved: every later operation with a conflicting effect must be transitively dependent on the previous operation of that effect.

A 25,000-node ordered effect-chain regression test was added. Existing tests continue to cover rejection of unordered conflicting effects and acceptance of explicitly ordered effects. This is a bounded implementation improvement; it does not imply that the full validator or runtime has linear cost in all dimensions. The implementation and regression test passed the complete Python 3.10/3.12/3.13 CI matrix on commit `b5eb99b` ([run 51277999165](https://github.com/md1god/NOVA/actions/runs/51277999165)).

## Empty correlation scan allocation · تخصيص ذاكرة المسح الفارغ

**Finding and correction:** `_scan_columns` previously checked only that `len(matrix) == len(target) * columns` before constructing one list per column. For an empty target and empty matrix, this equality holds for any positive column count, including the largest `i32`; the implementation could therefore attempt an enormous allocation before the correlation primitive rejected the zero-length data.

The scan now rejects targets shorter than three rows before shape multiplication and column construction. Three rows is already the minimum required by the correlation implementation. Regression coverage calls both the correlation-value scan and permutation-p scan with empty arrays and `2**31 - 1` columns, and expects an immediate `NovaError`; the tests passed in [CI run 51290353358](https://github.com/md1god/NOVA/actions/runs/51290353358) on Python 3.10, 3.12, and 3.13.

## Loop work-budget undercount · نقص حساب ميزانية عمل الحلقات

**Finding and correction:** before the correction, a loop body could contain array-valued constants and statistical operations, but the outer interpreter charged only the body node count per evaluation. The nested body execution did not receive the caller's `Budget`, so array-element and resampling work inside the body could bypass `max_work`.

Loop validation now requires every body node to produce a scalar `bool`, `i32`, `i64`, or `f64` value. This excludes array and statistical operations from loop bodies while preserving the existing scalar loop subset. A regression test injects an array-valued node into a body and requires both Python executors to reject the module. The draft specification, threat model, feature manifest, and support matrices now state this boundary.

The code and regression test passed the complete Python 3.10/3.12/3.13 workflow ([run 51290353358](https://github.com/md1god/NOVA/actions/runs/51290353358)). This does not make the interpreter a sandbox or turn its estimated work budget into a wall-clock or memory limit.

## Loop body cell budget · ميزانية خلايا لجسم الحلقة

**Finding and correction:** before the correction, a loop body executed without the caller's `Budget`, so `max_cells` did not constrain loop body iterations; body results could be counted repeatedly across iterations.

Loop body execution now receives a body budget of the remaining cells (`Budget(max_cells=budget.max_cells - cells)`), and body results do not accumulate across iterations. Evidence: `tests/test_budget.py` (`LoopCellBudgetTests`): with `Budget(max_cells=6)` and a loop body whose results exceed the remaining budget the run fails with a memory-budget `NovaError`; with `Budget(max_cells=7)` the same loop returns the same result for `limit` in (0, 1, 99).


## Python backend loop-body compilation cache

- **Discovered:** The `core.loop.fold` compilation path called `compile_graph` without the parent `_orders` and `_cache`, unlike conditional regions.
- **Implemented (verification pending):** PR #680 shares both structures and tests one validation per top-level compile.
- **Evidence status:** Exact-head CI remains pending.

## Receipt top-level field strictness · صرامة حقول الإيصال العلوية

**Finding and correction:** `verify_receipt` now rejects any top-level field outside `{format, graph, module, inputs, result, digests, backends, contracts}`, returning one `Unknown receipt field 'x'.` message per unknown field, sorted. The 0.1 rule (no `contracts`) is unchanged. Evidence: `tests/test_receipt.py` (`UnknownTopLevelFieldTests`): unknown field `future_meta` → `["Unknown receipt field 'future_meta'."]`; two unknowns (`zeta`, `alpha`) → sorted `["Unknown receipt field 'alpha'.", "Unknown receipt field 'zeta'."]`; a 0.1 receipt with `contracts` → `["A 0.1 receipt cannot carry contract verdicts."]`.

## Empty nested repeat expansion work · كلفة توسعة repeat الفارغة

**Finding and correction:** NOVA Text expansion previously bounded emitted lines, individual range sizes, and nesting depth, but did not bound total loop iterations across nested `repeat` blocks. Empty nested bodies emit no lines, so the expanded-line limit never advances even while the parser performs a combinatorial number of iterations.

The expander now counts each repeat-block visit, every actual iteration, and every source line scanned while finding a block boundary, rejecting expansion after 1,000,000 total work units. Counting block visits and boundary scans matters because zero-range blocks can be revisited or rescanned many times from an outer loop without emitting lines or performing inner iterations. The existing 250,000 emitted-line limit and depth limit remain separate. Regression tests cover nested empty ranges, 1,001 zero-range blocks revisited from an outer loop, and repeated scanning of a large empty body.

The code and regression tests passed the complete Python 3.10/3.12/3.13 workflow ([run 51290353358](https://github.com/md1god/NOVA/actions/runs/51290353358)).

## Unhashable graph names · أسماء رسوم غير قابلة للتجزئة

**Finding and correction:** `validate_module` built its body-graph lookup using every dictionary graph's raw `name` value before validating that the name was a string. A malformed list/dictionary name therefore raised an unhandled Python `TypeError` instead of the expected `NovaError` validation diagnostic.

The lookup now includes only string names, allowing the normal graph-name validation to reject malformed values. A regression test supplies a list-valued graph name and expects the ordinary non-empty-name `NovaError`; it passed in the complete Python 3.10/3.12/3.13 workflow ([run 51290353358](https://github.com/md1god/NOVA/actions/runs/51290353358)).

## Graph-count limit checked after graph-name indexing · فحص حد الرسوم بعد فهرسة الأسماء

**Finding and correction:** `validate_module` previously built the graph-name lookup before checking `Limits.max_graphs`. An over-limit module therefore incurred avoidable indexing work before the configured graph-count limit rejected it. The count check now runs first. A regression test uses dictionary objects whose `.get()` raises, proving that graph-name inspection does not begin when the module already exceeds the limit. The regression passed in the full Python 3.10/3.12/3.13 workflow ([run 51290353358](https://github.com/md1god/NOVA/actions/runs/51290353358)).


## Independent binary64 square-root oracle · مرجع مستقل للجذر التربيعي binary64

Added `tests/test_sqrt_oracle.py` with an 800-digit `Decimal.sqrt` oracle, 12 distinct curated binary64 boundary inputs (including both signed zeros and subnormal edges), and 128 deterministic positive finite samples. It compares exact result bits through the reference interpreter and Python backend entry paths. Both Python paths currently delegate `core.f64.sqrt` to the same `numeric.evaluate` implementation, so this is not evidence from two independent Python square-root algorithms.

`tests/generate_sqrt_oracle_vectors.py` emits the same 140 input/output bit-pattern vectors from the Decimal oracle. `tests/js/test_sqrt_oracle.mjs` checks JavaScript `Math.sqrt` against those vectors. The oracle ran with explicit runner-architecture verification on Ubuntu x64, Ubuntu ARM64, and macOS ARM64 in runs [51392086375](https://github.com/md1god/NOVA/actions/runs/51392086375) (commit `a69cfc8`) and [51407945252](https://github.com/md1god/NOVA/actions/runs/51407945252) (merged commit `872aa8a`); both runs also passed the Python test matrix and Pages deploy. The earlier expanded-suite run [51388427988](https://github.com/md1god/NOVA/actions/runs/51388427988) was superseded before completion.

This is high-precision differential evidence for the tested inputs, not a proof over all binary64 values.

## Independent binary64 arithmetic oracle · مرجع مستقل لحساب binary64

Added `tests/test_f64_oracle.py` with an exact-rational oracle built from `fractions.Fraction`: each finite input pair is converted exactly, the operation is computed rationally, and the result is rounded once through Python's correctly rounded Fraction-to-float conversion, with explicit IEEE signed-zero handling for `-0 + -0`, `-0 - +0`, products/quotients of zeros, and underflow signs. The suite checks `core.f64.{add,sub,mul,div}`, all six comparisons, `neg`, and `abs` through both the reference interpreter and generated Python backend entry paths; both Python paths share scalar `numeric.evaluate` implementation code, so this verifies entry paths rather than two independent Python algorithms.

Coverage is 41 curated input pairs (all signed-zero combinations, exact cancellation, subnormals, normal/min/max boundaries, `2**53`, overflow boundaries, zero divisors) plus 128 deterministic seeded pairs, yielding 169 unique input pairs and 244 unique unary inputs. Results requiring an error (overflow, zero divisor) must raise `NovaError` in both Python entry paths. `tests/generate_f64_oracle_vectors.py` emits the same 169 pairs as a JSON fixture with rational oracle results, and `tests/js/test_f64_oracle.mjs` checks JavaScript arithmetic bit-for-bit, comparisons, and `neg`/`abs` (2,028 checks total; non-finite JavaScript arithmetic is required wherever the oracle expects NOVA's overflow/zero-division error).

Local verification: `python -m unittest tests.test_f64_oracle -v` passed 2 tests in 0.751s, and the generated JavaScript fixture check printed `PASS: JavaScript f64 operations matched the independent rational oracle for 169 input pairs (2028 checks).` CI runs both oracle suites on Ubuntu x64 and Ubuntu ARM64 per commit with architecture assertions, and macOS ARM64 runs the same suites in `.github/workflows/sqrt-macos.yml` (scheduled/manual). The latest per-commit run [51431264169](https://github.com/md1god/NOVA/actions/runs/51431264169) on commit `5143c9b` passed all 397 tests on Python 3.10/3.12/3.13, both Ubuntu oracle jobs, all conformance checks, and Pages deployment. This is finite differential evidence, not a proof over all binary64 values; composite `f64[]` and statistical oracles remain open.

## CI runner starvation and recovery triggers · تجويع مشغّلات CI ومشغّلات الاستعادة

**Finding and correction:** On PR #76, run [51400073001](https://github.com/md1god/NOVA/actions/runs/51400073001) concluded `failure` even though all three Python test jobs and both Ubuntu oracle jobs succeeded. Only `f64.sqrt oracle (macOS ARM64)` (job `158817003979`) was non-successful: it entered the queue at 17:55:23 UTC, received no runner (`runner_name` empty, zero steps), and was cancelled by GitHub at 18:10:25 UTC after about 15 minutes. Because `deploy` depended on the whole `sqrt-portability` matrix, deployment was skipped as well. The same macOS job passed in runs `51392086375` and `51407945252`, so this is intermittent hosted-runner capacity rather than a test failure; job-level `continue-on-error` is evaluated inside a job and cannot cover a cancellation before the first step.

The macOS ARM64 oracle now runs in its own scheduled/manual workflow (`.github/workflows/sqrt-macos.yml`) with the same architecture assertion and vectors. Per-commit `tests.yml` gates Python 3.10/3.12/3.13 and the Ubuntu x64/ARM64 oracle jobs, so Pages deployment no longer depends on macOS runner availability. No per-commit macOS pass is claimed for a run whose macOS job is cancelled; a scheduled/manual run counts only when it actually receives a runner and passes.

**Recovery trigger correction:** `.github/workflows/ci-failure-recovery-trigger.yml` listed workflow file names (`tests.yml`, `drain-stale-tests.yml`, `prune-merged-branches.yml`, `repository-maintenance-trigger.yml`) under `workflow_run.workflows`. GitHub matches that filter against workflow display names, so the recovery workflow never fired (no `CI failure recovery` run existed for run `51400073001`). It now lists the display names (`NOVA tests and Pages deploy`, `Drain stale NOVA test runs`, `Prune merged pull-request branches`, `Prune superseded Dependabot action PRs`, `Repository maintenance`). The scheduled macOS oracle workflow is intentionally not in the automatic recovery list, so macOS runner-pool capacity does not generate recurring CI-failure issues.

**Verification:** Push run [51410075140](https://github.com/md1god/NOVA/actions/runs/51410075140) on commit `21b19f0` passed all five jobs (Python 3.10/3.12/3.13, Ubuntu x64/ARM64 oracle, and Pages deploy). GitHub created a `CI failure recovery` run ([51410804198](https://github.com/md1god/NOVA/actions/runs/51410804198)) from that completed workflow run and skipped its recovery job because the test run succeeded, confirming the display-name trigger now matches. Cancelled PR run `51400073001` predates the fix and is not retroactively recovered; the external recovery workflow retries only `failure`, `timed_out`, and `startup_failure`, not `cancelled`.

Manual macOS oracle dispatch [51415034594](https://github.com/md1god/NOVA/actions/runs/51415034594) for commit `2471e32` was cancelled before a runner started (job `158868782336`, zero steps), confirming hosted macOS capacity remains intermittent and that keeping the macOS oracle out of the per-commit required gate is necessary. Push run [51414966852](https://github.com/md1god/NOVA/actions/runs/51414966852) for `2471e32` passed all test/oracle jobs on attempt 1, but the Pages deploy failed on attempt 1 (`No artifacts named "github-pages" were found`) and on rerun attempt 2 (`Multiple artifacts named "github-pages" were unexpectedly found for this workflow run. Artifact count is 2`); the failed deploy was therefore a rerun/artifact-state issue, not a test or oracle failure.

## Deterministic seeded fuzzing · تلعيب عشوائي حتمي ببذور ثابتة

Added `tests/test_fuzz_deterministic.py`: five fixed-seed, fixed-count mutation suites covering NOVA Text parsing (350 mutations), JSON module loading (250), structural validation (220), receipt verification (180), and the observation archive reader (250). `tests/test_browser_verifier.py` adds 250 seeded receipt mutations for the JavaScript verifier (1,500 mutations total). Each mutation must either return a valid result or raise `NovaError`; receipt verification returns a problem list rather than raising a host exception. The minimized regression cases from the earlier audits remain in `tests/test_core.py`, `tests/test_loops.py`, `tests/test_limits.py`, `tests/test_text.py`, `tests/test_obs.py`, `tests/test_receipt.py`, and `tests/test_browser_verifier.py`.

Local verification: `python -m unittest discover -s tests -p "test_fuzz_deterministic.py" -v` passed 5 tests in 0.216s, and the browser-verifier suite passed 9 tests in 4.718s including the seeded mutation test. No unexpected host-language exception or acceptance disagreement was found in these seeded runs; this is finite evidence, not exhaustive proof. Any future finding should be minimized into a committed regression case.

## Superseded Dependabot action hygiene · نظافة طلبات Dependabot المتجاوزة

Added `tools/prune_superseded_dependabot.py`, `tests/test_dependabot_hygiene.py`, and `.github/workflows/prune-superseded-dependabot.yml`. The workflow runs only on a weekly schedule (`17 3 * * 1`) or manual dispatch, never on pushes or pull requests, and has `contents: write`, `issues: write`, and `pull-requests: write` permissions. The tool considers only `dependabot[bot]` pull requests whose head repository is this repository and whose branch starts with `dependabot/github_actions/`. It skips merged PRs (the merged-branch pruning workflow owns those), compares every action version added by the PR's patch against the highest action version pinned on the default branch (reading `# vX.Y.Z` markers on SHA-pinned lines and tags on tag-pinned lines), and only closes/deletes when every bumped action is already matched or exceeded. Nested action paths such as `github/codeql-action/init` are supported, and an already-missing branch (`422 Reference does not exist`) is treated as deleted. `--dry-run` reports candidates without side effects.

Local verification: `python -m unittest discover -s tests -p "test_dependabot_hygiene.py" -v` passed 8 tests. A local `--dry-run` against `md1god/NOVA` identified four closed, unmerged Dependabot action PRs whose obsolete branches were already superseded by main-branch pins: #64 (`actions/checkout-7`), #65 (`actions/github-script-9`), #66 (`actions/setup-node-7`), and #67 (`actions/setup-python-7`). Manual dispatch of `.github/workflows/prune-superseded-dependabot.yml` on `main` ([run 51415038991](https://github.com/md1god/NOVA/actions/runs/51415038991)) completed successfully. GitHub API checks then showed all four PRs still `closed`, `merged=False`, and the repository branch list contained only `main`, confirming the four obsolete branches were deleted.

## Benchmarks at documented limits · قياس الأداء والذاكرة عند الحدود الموثقة

Added `benchmarks/limits_bench.py`, `benchmarks/LIMITS.md`, `benchmarks/results-limits-2026-12-23.json`, and `tests/test_limits_bench.py`. The harness measures wall-clock time and `tracemalloc` peak traced Python allocation for six workloads: NOVA Text parsing (100,000 nodes), validation of 250,000 total nodes, rejection of a 100,001-node graph, rejection of 250,001 total nodes, reference-interpreter execution of a 100,000-node graph under matching `Budget(100000,100000,100000)`, and `core.f64a.sum` over 1,000,000 `f64` elements. Each workload is result-checked before timing; `--smoke` uses tiny sizes and is exercised by `test_limits_bench.py`.

Recorded local run (`--repeats 5 --warmup 1`) on CPython 3.13.7, Windows 10 x64 (10.0.19045), 4 logical CPUs: parsing median 443.310 ms with 95,677,228 traced peak bytes; validating 250,000 nodes 2394.871 ms with 75,577,353 bytes; rejecting the over-limit graph 0.014 ms (the per-graph count check runs before node validation); rejecting 250,001 total nodes 1925.240 ms with 75,577,353 bytes (the first two 100,000-node graphs are fully validated before the total check); interpreting 100,000 nodes 1286.222 ms with 62,544,140 bytes; summing 1,000,000 `f64` values 936.350 ms with 8,655,611 bytes (fixture uses repeated `1.25`, so shared float objects make this a lower bound for distinct elements). These are sampled single-machine measurements, not a universal performance claim, RSS measurement, native-code result, wall-clock guarantee, or sandbox boundary. Local smoke test passed (1 test, 0.502s; additionally `--repeats 2 --warmup 0` smoke run passed). CI verification is recorded after the commit is pushed. **Loop compilation reuse (implemented, verification pending):** one top-level `compile_graph` call now threads the validated order map and compiled-graph cache into nested conditional branches and loop bodies. `tests/test_pybackend.py::CompileCacheTests` checks that module validation happens once and that a compiled loop returns the expected result. This proves reuse semantics, not a quantified runtime speedup.


## GitHub Actions checkout credential persistence · منع حفظ بيانات اعتماد checkout

The repository security/quality audit [run 51430490940](https://github.com/md1god/NOVA/actions/runs/51430490940) reported five medium-severity `artipacked` warnings: three checkout steps in `tests.yml`, one in `sqrt-macos.yml`, and one in `prune-superseded-dependabot.yml` used the default credential-persistence behavior. This was a configuration warning, not evidence of a confirmed credential leak. All five checkout steps now set `persist-credentials: false`; the Dependabot cleaner continues to receive `GITHUB_TOKEN` explicitly for API calls only. The security/quality audit [51431264924](https://github.com/md1god/NOVA/actions/runs/51431264924) and full test/Pages run [51431264169](https://github.com/md1god/NOVA/actions/runs/51431264169) both passed. The five prior `artipacked` warnings no longer appear in the updated `zizmor` log.


## Extreme-scale statistics · الإحصاء عند المقاييس العددية القصوى

**Implemented · منفَّذ.** The mean keeps the ordinary `math.fsum` path when safe and falls back to an exactly rounded rational mean over integer units of `2^-1074` when an intermediate sum overflows. Scaled fallbacks preserve representable sample variances when squared-deviation sums overflow; sample standard deviation is computed from scaled variance components when the variance underflows to zero or exceeds binary64. Cohen's d and mean-based bootstrap/permutation operations use the overflow-resistant mean, with a scale-invariant fallback for the standardized effect. Regression coverage lives in `tests/test_numeric.py` and runs through both the reference interpreter and compiled Python backend. The browser verifier's `f64[] mean` mirrors Python's exact-ratio fallback using BigInt units and one rounding of the final ratio, covered by `tests/test_browser_arrays.py` with fsum-overflow, fsum-safe large-magnitude, and tiny-residual cases. `f64[] sum` remains conservatively unsupported near magnitude overflow. The variance boundary test compares against an independent exact-`Fraction` calculation; this is finite regression coverage, not a universal IEEE-754 proof.

<div dir="rtl" lang="ar">

**منفَّذ.** يحتفظ المتوسط بمسار `math.fsum` المعتاد عندما يكون آمنًا، ويستخدم عند فيض الجمع الوسيط حسابًا كسريًا دقيقًا لقيم binary64 بوحدات صحيحة من `2^-1074` مع تقريب واحد للنتيجة. وتحافظ المعالجة المطبّعة على التباين العيني القابل للتمثيل عندما تفيض مجاميع مربعات الانحرافات؛ ويُحسب الانحراف المعياري من مكونات التباين المطبّعة عندما ينكمش التباين إلى الصفر أو يتجاوز نطاق binary64. وتستخدم Cohen's d وعمليات bootstrap واختبارات التبديل المعتمدة على المتوسط المتوسط المقاوم للفيض، مع مسار ثابت القياس لحجم الأثر. توجد اختبارات الانحدار في `tests/test_numeric.py` وتُشغّل على المفسّر المرجعي ومنفّذ Python المترجم. ويطابق `mean` في متحقق المتصفح الحساب النسبي الدقيق الاحتياطي في Python باستخدام BigInt ووحدات `2^-1074` وتقريب واحد للنسبة النهائية؛ ويغطيه `tests/test_browser_arrays.py` بحالات فيض `fsum`، وحالات المقادير الكبيرة التي لا يفيض فيها، وباقٍ صغير كان التطبيع سيسقطه. ويظل `sum` غير مدعوم تحفظيًا قرب فيض مجموع المقادير. وتقارن حالة حدّ التباين بحساب مستقل باستخدام `Fraction` الدقيق؛ هذه تغطية انحدار محدودة وليست برهانًا شاملًا على IEEE-754.

</div>


## Receipt graph validation hardening · تشديد التحقق من الرسوم عند إنشاء الإيصالات

**Implemented · منفَّذ.** Receipt creation now validates the complete NOVA module before resolving the requested graph or inspecting contract declarations. Missing, empty, or non-list `graphs` collections; non-object graph entries; missing/blank graph names; and malformed contract declarations fail through controlled `NovaError` validation instead of leaking host-language exceptions. The validated topological execution order is reused by receipt execution, avoiding a second full validation pass. Receipt verification also reports malformed graph collections as problem strings, including when the module digest has been recomputed to match the malformed content. Regression tests cover both `make_receipt` and `verify_receipt`.

Post-merge verification on `main` commit `ff92ac8` ([run 51604581069](https://github.com/md1god/NOVA/actions/runs/51604581069)): 427 unit tests passed on each of Python 3.10, 3.12, and 3.13; interpreter and Python conformance passed 129/129; WASM passed 93/129 supported cases with 36 unsupported cases skipped and zero failures; both Ubuntu x64/ARM64 f64 oracle jobs passed; and GitHub Pages deployment succeeded. The separate security/quality run [51604581628](https://github.com/md1god/NOVA/actions/runs/51604581628) completed successfully. Trivy's log reported zero language-specific package files and zero configuration files detected in this repository snapshot, so this successful audit is not described as a complete dependency inventory.

<div dir="rtl" lang="ar">

**منفَّذ.** أصبح إنشاء الإيصالات يتحقق من وحدة NOVA كاملة قبل اختيار الرسم المطلوب أو قراءة إعلانات العقود. قوائم `graphs` المفقودة أو الفارغة أو ذات النوع غير الصحيح، وعناصر الرسم غير الكائنية، وأسماء الرسوم المفقودة أو الفارغة، وإعلانات العقود المشوهة تُرفض عبر `NovaError` مضبوط بدل تسريب استثناءات لغة المضيف. ويُعاد استخدام ترتيب التنفيذ الذي أنتجه التحقق، فلا تتكرر دورة التحقق كاملة عند تنفيذ الإيصال. كما يعيد `verify_receipt` مشكلات نصية واضحة عند وجود قوائم رسوم مشوهة، حتى عندما يُعاد حساب بصمة الوحدة لتطابق المحتوى المشوه. تغطي اختبارات الانحدار مساري `make_receipt` و`verify_receipt`.

التحقق بعد الدمج على `main` في الالتزام `ff92ac8` ([التشغيل 51604581069](https://github.com/md1god/NOVA/actions/runs/51604581069)): اجتاز كل إصدار من Python 3.10 و3.12 و3.13 عدد 427 اختبارًا؛ واجتاز المفسّر وPython المطابقة في 129/129؛ واجتاز WASM عدد 93/129 من الحالات المدعومة مع تخطي 36 حالة غير مدعومة وصفر إخفاقات؛ ونجح مرجعا Ubuntu x64 وARM64 للأعداد العائمة؛ واكتمل نشر GitHub Pages. كما اكتمل فحص الأمن والجودة المنفصل [51604581628](https://github.com/md1god/NOVA/actions/runs/51604581628) بنجاح. سجّل Trivy عدم اكتشاف ملفات حزم خاصة بلغة برمجة أو ملفات إعداد في لقطة المستودع هذه؛ لذلك لا نصف هذا الفحص الناجح بأنه حصر كامل للاعتماديات.

</div>

## Receipt backend declaration integrity · سلامة إعلان منفّذات الإيصال

**Finding and correction:** `verify_receipt` previously replayed every receipt on the interpreter and Python backend but did not require or validate the receipt's `backends` metadata. A receipt could therefore omit the declaration or claim an unrelated backend list while still being reported as verified. Both Python and browser verification now require the field and accept only the exact ordered list `["interpreter", "python"]`; Python replays both declared implementations, while the browser verifier checks the declaration without claiming to execute Python. Regression tests cover a missing field, empty/partial/reversed/extra lists, a string, and null in both verifiers. This checks truthful metadata; it does not make receipts authentic or signed.

**Post-merge verification:** On main commit ffbdabb904b286cd21fd255821361127ea88157b, workflow [51608458287](https://github.com/md1god/NOVA/actions/runs/51608458287) passed. Python 3.10, 3.12 and 3.13 each passed 429 unit tests; interpreter and Python conformance each passed 129/129 cases; WASM passed its supported subset (93/129), skipped 36 unsupported cases, and had 0 failures. Independent f64 oracle jobs passed on Ubuntu x64 and ARM64. The GitHub Pages deployment completed successfully at https://md1god.github.io/NOVA/.

<div dir="rtl" lang="ar">

**الخلل والإصلاح:** كان `verify_receipt` يعيد تشغيل كل إيصال على المفسّر ومنفّذ Python، لكنه لم يكن يشترط وجود بيانات `backends` الوصفية أو يتحقق منها. لذلك كان يمكن حذف الإعلان أو الادعاء بقائمة منفّذات مختلفة، مع استمرار ظهور الإيصال على أنه متحقق. أصبح متحققا Python والمتصفح يشترطان الحقل ويقبلان القائمة المرتبة المطابقة تمامًا `["interpreter", "python"]`؛ يعيد متحقق Python تشغيل المنفّذين، بينما يتحقق متصفح الويب من الإعلان دون الادعاء بأنه يشغّل Python. تغطي اختبارات الانحدار الحقل المفقود والقوائم الفارغة والجزئية والمعكوسة والزائدة، وكذلك القيمة النصية و`null` في المتحققين. هذا يضمن صدق البيانات الوصفية فقط؛ ولا يجعل الإيصالات موثّقة المصدر أو موقّعة.

**التحقق بعد الدمج:** على main في الالتزام ffbdabb904b286cd21fd255821361127ea88157b، نجح تشغيل [51608458287](https://github.com/md1god/NOVA/actions/runs/51608458287). اجتاز كل إصدار من Python 3.10 و3.12 و3.13 عدد 429 اختبارًا؛ واجتاز كل من المفسّر وPython المطابقة في 129/129 حالة؛ واجتاز WASM الحالات المدعومة (93/129)، مع تخطي 36 حالة غير مدعومة وصفر إخفاقات. ونجح مرجعا f64 المستقلان على Ubuntu x64 وARM64. كما اكتمل نشر GitHub Pages بنجاح على https://md1god.github.io/NOVA/.

</div>



## Receipt replay side-effect isolation and CLI/signature checks

- **Discovered:** `_noop_grants` created real network/database capabilities; `verify_receipt` could start loopback services and shared a process-global SQLite directory. The CLI followed final symlinks and could block on special files. Signature verification canonicalized before validating the key and ignored unknown wrapper fields.
- **Implemented (verification pending):** PR #685 replaces the shared temp directory with per-receipt inert replay state; each verification backend receives an independent replay state, and platform effects use deterministic in-memory substitutes, and the `assumption` text explicitly states that no external host I/O is performed. The CLI opens regular files with `O_NOFOLLOW`/`O_NONBLOCK`; signature wrappers require the exact field set and validate key/receipt canonicalization safely.
- **Regression coverage:** Host network/SQLite calls are patched to fail during effectful receipt creation and verification; tests cover separate per-receipt state, symlink/FIFO rejection, unknown fields, invalid keys and non-canonical payloads.
- **Evidence status:** Exact-head CI is pending.

## NOVA Text oversized loop limit token · منع تسريب استثناء تحويل عدد الحلقات
**Finding and correction:** `core.loop.fold` parses its `@max_iters` decimal token before semantic validation. The parser previously called `int(raw)` for any digit sequence accepted by its integer regex. A token longer than Python's configured decimal conversion limit could leak a host `ValueError` instead of a line-scoped `NovaError`. The parser now rejects tokens with more digits than the supported `MAX_ITERS_LIMIT` requires before conversion. Semantic range validation remains in `loops.check_attributes` (1–1,000,000,000).

Regression coverage: `tests/test_text.py::NovaTextTests.test_oversized_loop_max_iters_literal_is_a_nova_error` uses a 5,000-digit token and requires a line-numbered `NovaError`.

<div dir="rtl" lang="ar">

**الخلل والإصلاح:** يحوّل محلّل `core.loop.fold` قيمة `@max_iters` العشرية قبل التحقق الدلالي. كان يستدعي `int(raw)` لأي سلسلة أرقام تطابق النمط، وقد يؤدي الرمز الأطول من حد التحويل العددي في Python إلى تسريب `ValueError` بدل `NovaError` مرتبط برقم السطر. أصبح المحلّل يرفض الرموز التي تتجاوز عدد أرقام الحد المدعوم قبل التحويل. ويظل التحقق من المجال الدلالي في `loops.check_attributes` (من 1 إلى 1,000,000,000).

اختبار الانحدار: `tests/test_text.py::NovaTextTests.test_oversized_loop_max_iters_literal_is_a_nova_error` يستخدم رمزًا من 5,000 رقم ويتطلب `NovaError` مع رقم السطر.

</div>


## CI job timeouts · مهل وظائف التكامل المستمر

**Finding and correction:** The primary `.github/workflows/tests.yml` jobs had no explicit job-level timeout. The stale-run cleanup workflow only targets `main`, so it does not clean up a stuck pull-request run. The PR #97 workflow had no explicit time budget for its unit-test, oracle, or deployment jobs; its stale-run cleanup also did not target pull-request runs. The timeout limits added here are preventative safeguards, not a diagnosis of a particular stalled run. The workflow now sets 20 minutes for the Python test/conformance matrix, 10 minutes per f64 oracle job, and 15 minutes for Pages deployment. This bounds runner occupancy; it does not claim to diagnose the underlying stalled job.

<div dir="rtl" lang="ar">

**الخلل والإصلاح:** لم تكن وظائف `.github/workflows/tests.yml` الأساسية تملك مهلة تنفيذ محددة على مستوى الوظيفة. كما أن Workflow تنظيف التشغيلات القديمة يستهدف فرع `main` فقط، ولا ينظف تشغيلات PR العالقة. لم تكن وظائف الاختبار وoracle والنشر في Workflow الخاص بـPR #97 تملك مهلًا صريحة، كما أن تنظيف التشغيلات القديمة لا يستهدف تشغيلات طلبات السحب. المهل المضافة هنا إجراء وقائي، وليست تشخيصًا لتعليق محدد. أُضيفت الآن مهلة 20 دقيقة لمصفوفة اختبارات ومطابقة Python، و10 دقائق لكل وظيفة oracle لـf64، و15 دقيقة لنشر Pages. هذه الحدود تمنع احتجاز المشغّلات بلا نهاية، لكنها لا تدّعي تشخيص السبب الأصلي لتعليق الوظيفة.

</div>


## Browser precondition scheduling parity · تكافؤ جدولة الشروط المسبقة في المتصفح

**Finding and correction:** The browser verifier previously evaluated a graph's nodes in a valid topological order but checked all `requires` contracts only after the entire graph had run. The Python reference validator instead prioritizes each required node and its dependency closure, and the interpreter fails immediately when that boolean evaluates to false. As a result, an unrelated node could fail first in the browser (or consume loop-replay work) even though the reference interpreter would stop at the failed precondition. This did not make a false receipt verify, but it changed failure precedence and did not preserve execution semantics.

The browser validator now uses the same urgent-first, code-point node-id priority for Kahn scheduling. The browser executor checks each required node immediately after evaluating it, including required input nodes, and retains end-of-graph evaluation for `ensures`. A regression receipt contains a false required boolean and an independent checked-overflow node; the browser must report the precondition failure first. Coverage: `tests/test_browser_verifier.py::BrowserVerifierContractTests.test_failed_precondition_preempts_unrelated_overflow`.

<div dir="rtl" lang="ar">

**الخلل والإصلاح:** كان متحقق المتصفح ينفّذ عقد الرسم بترتيب صحيح طوبولوجيًا، لكنه يؤجل فحص جميع شروط `requires` إلى ما بعد تنفيذ الرسم كاملًا. أما مدقّق Python المرجعي فيقدّم كل عقدة مطلوبة وتبعياتها، ويتوقف المفسّر فور تقييم الشرط المنطقي المطلوب إلى `false`. لذلك كان من الممكن أن يفشل المتصفح في عقدة مستقلة قبل إظهار فشل الشرط، أو يستهلك عملًا إضافيًا في إعادة تشغيل الحلقة، رغم أن المفسّر المرجعي كان سيتوقف عند الشرط الفاشل. لم يكن ذلك يجعل إيصالًا خاطئًا متحققًا، لكنه غيّر أسبقية الأخطاء ولم يحافظ على دلالات التنفيذ.

أصبح متحقق المتصفح يستخدم أولوية Kahn نفسها: العقد المطلوبة وتبعياتها أولًا، ثم ترتيب معرّفات العقد بنقاط Unicode. ويفحص المنفّذ كل عقدة `requires` فور تقييمها، بما في ذلك عقد الإدخال، مع إبقاء فحص `ensures` في نهاية الرسم. يحتوي إيصال الانحدار على شرط منطقي مطلوب قيمته false وعقدة مستقلة يحدث فيها فيض حسابي؛ ويجب أن يعرض المتصفح فشل الشرط أولًا. التغطية: `tests/test_browser_verifier.py::BrowserVerifierContractTests.test_failed_precondition_preempts_unrelated_overflow`.

</div>

## Duplicate input names in receipt CLI · منع تكرار أسماء المدخلات في CLI الإيصالات

**Finding and correction:** `nova-receipt make` previously built its input mapping with a dictionary comprehension over repeated `--input` arguments. Repeating a name silently kept the last value, unlike `nova`, which rejects duplicate input names. The receipt CLI now parses the arguments explicitly and raises `NovaError` on a repeated name before reading or executing the module. Regression coverage: `tests/test_receipt.py::ReceiptTests.test_receipt_make_rejects_duplicate_input_names`.

<div dir="rtl" lang="ar">

**الخلل والإصلاح:** كان `nova-receipt make` ينشئ خريطة المدخلات باستخدام بناء قاموسي مباشر من وسائط `--input` المتكررة؛ لذلك كان تكرار الاسم يستبدل القيمة السابقة بالأخيرة بصمت، على خلاف أمر `nova` الذي يرفض أسماء المدخلات المكررة. أصبح CLI الإيصالات يحلل الوسائط صراحةً ويرفع `NovaError` عند تكرار الاسم، قبل تحميل الوحدة أو تنفيذها. اختبار الانحدار: `tests/test_receipt.py::ReceiptTests.test_receipt_make_rejects_duplicate_input_names`.

</div>

## Reproducible computation pilot · تجربة الحساب القابل لإعادة التحقق

**Experiment added:** CI now runs `tools/reproducibility_experiment.py` over 20 fixed `i32` arithmetic/comparison cases. Each case is checked against an independent Python oracle, the NOVA reference interpreter, and the Python backend. The experiment creates a receipt, verifies its replay, then alters the result and recomputes the result digest; rejection therefore tests semantic replay rather than only stale-checksum detection. The JSON report includes per-case outcomes and timings.

**Interpretation boundary:** this is not an LLM comparison. No model generated any solution, and no token or model cost was measured. It tests whether the current NOVA receipt path reproducibly validates this narrow class of calculations. It does not prove general Python-vs-NOVA superiority, broad security, authorship, or truth of external claims.

<div dir="rtl" lang="ar">

**إضافة التجربة:** يشغّل CI الآن `tools/reproducibility_experiment.py` على عشرين حالة ثابتة من العمليات الحسابية والمقارنات `i32`. تُقارن كل حالة بمرجع مستقل مكتوب بـPython، وبالمفسّر المرجعي لـNOVA، ومنفّذ Python. تنشئ التجربة إيصالًا وتتحقق من إعادة تشغيله، ثم تغيّر النتيجة وتعيد حساب بصمتها؛ وبذلك يختبر الرفض إعادة التنفيذ الدلالية، لا مجرد اكتشاف بصمة قديمة غير متطابقة. يتضمن تقرير JSON نتائج كل حالة وقياساتها الزمنية.

**حدود التفسير:** هذه ليست مقارنة لنموذج ذكاء اصطناعي. لم يُنتج أي نموذج الحلول، ولم يُقَس استهلاك الرموز أو تكلفة النموذج. تختبر التجربة قدرة مسار الإيصالات الحالي في NOVA على التحقق القابل لإعادة الإنتاج من فئة ضيقة من الحسابات. ولا تثبت تفوقًا عامًا لـNOVA على Python، أو أمانًا شاملًا، أو هوية المنشئ، أو صحة ادعاءات خارجية.

</div>


The pilot also includes a deliberate wrong-algorithm negative control: the task is to multiply 6 by 7, but the valid graph performs addition. NOVA successfully reproduces the graph's result (13), while the independent task oracle identifies that it is not the requested answer (42). This is intentional: a receipt proves what the declared graph computed, not that the graph correctly represents the user's task or that its specification is true.

<div dir="rtl" lang="ar">

تتضمن التجربة أيضًا حالة ضبط سلبية بخوارزمية خاطئة عمدًا: المطلوب ضرب 6 في 7، لكن الرسم الصحيح بنيويًا ينفّذ عملية الجمع. تنجح NOVA في إعادة إنتاج نتيجة الرسم (13)، بينما يكتشف مرجع المهمة المستقل أنها ليست الإجابة المطلوبة (42). هذا مقصود: الإيصال يثبت ما حسبه الرسم المعلن، ولا يثبت أن الرسم يمثّل طلب المستخدم بشكل صحيح أو أن مواصفاته صحيحة.

</div>


## Parallel workstream audit snapshot · لقطة تدقيق مسارات العمل المتوازية

**2026-12-25 — inventory only, not a completed full audit.** The recursive Git tree at `c7aa8f9654a5472afd10a039817c2d80e99cf505` contained 330 file blobs and 22 directory entries (352 total; tree not truncated): 15 files under `src/`, 56 under `tests/`, and 19 under `docs/`. A targeted review of the Core validator, loop/region semantics, NOVA Text parser, Python/WASM backends, receipt handling, Core v1 design, control-flow RFC, decision register, support matrix, feature status, and threat model is recorded in `docs/STAGE-0-CONTENT-AUDIT.md`. This does **not** mean all tracked files were read or tested; full Stage 0 audit remains open.

W0–W4 have reviewable research artifacts: Stage 0 inventory, Core v1 decisions C1–C14, and W2–W4 frontend/backend/security briefs. These are documentation/research deliverables only; they do not add runtime features or freeze Core v1. See `docs/PARALLEL-EXECUTION-STATUS.json` for current evidence-backed status.

<div dir="rtl" lang="ar">

**2026-12-25 — لقطة جرد وليست تدقيقًا شاملًا مكتملًا.** احتوت شجرة Git عند الالتزام `c7aa8f9654a5472afd10a039817c2d80e99cf505` على 330 ملفًا و22 مجلدًا (352 مدخلًا، دون اقتطاع): 15 ملفًا تحت `src/` و56 تحت `tests/` و19 تحت `docs/`. سُجلت مراجعة مستهدفة للمدقق ودلالات الحلقات والمناطق ومحلل NOVA Text ومنفّذات Python وWASM والإيصالات وتصميم Core v1 ومقترح التحكم وسجل القرارات ومصفوفة الدعم وحالة الميزات ونموذج التهديد في `docs/STAGE-0-CONTENT-AUDIT.md`. لا يعني ذلك قراءة أو اختبار كل الملفات؛ يظل تدقيق المرحلة 0 الكامل مفتوحًا.

أصبحت لدى W0–W4 مخرجات بحث قابلة للمراجعة: جرد المرحلة 0، وقرارات Core v1 من C1 إلى C14، وموجزات اللغة والمنفّذات والأمان. هذه مخرجات توثيق وبحث فقط؛ لا تضيف ميزات تشغيلية ولا تجمد Core v1. راجع `docs/PARALLEL-EXECUTION-STATUS.json` للحالة المبنية على الأدلة.

</div>


## W5–W7 research snapshot · لقطة بحث W5–W7

W5–W7 now have English/Arabic research briefs covering package/FFI trust boundaries, the incomplete developer toolchain, and the distinction between observation archives, replayable receipts, and formal proof. These are research artifacts only: NOVA has no general package registry, complete SDK/LSP, or proof checker at this snapshot. See `docs/PARALLEL-RESEARCH-W5-W7.md` and the live tracker.

<div dir="rtl" lang="ar">

أصبحت لدى W5–W7 موجزات بحث باللغتين حول حدود الثقة للحزم وFFI، وعدم اكتمال أدوات التطوير، والفصل بين أرشيف الملاحظات والإيصالات القابلة لإعادة التشغيل والبراهين الرسمية. هذه مخرجات بحث فقط؛ لا يوجد في هذه اللقطة سجل حزم عام أو SDK/LSP مكتمل أو مدقق براهين. راجع `docs/PARALLEL-RESEARCH-W5-W7.ar.md` ولوحة الحالة.

</div>


## W8–W10 research snapshot · لقطة بحث W8–W10

W8–W10 now have English/Arabic research briefs for provider-neutral agent exchange, application/hardware vertical slices, and enforceable governance. They are research deliverables, not implementations: there is no interoperable agent protocol, production application destination, custom hardware backend, or fully enforced governance workflow claimed here. See `docs/PARALLEL-RESEARCH-W8-W10.md` and the live status tracker.

<div dir="rtl" lang="ar">

أصبحت لدى W8–W10 موجزات بحث باللغتين لتبادل الملفات بين الوكلاء، والنماذج المتكاملة للتطبيقات والعتاد، والحوكمة القابلة للفرض. هذه مخرجات بحث وليست تنفيذات: لا ندعي وجود بروتوكول وكلاء متوافق أو وجهة تطبيق إنتاجية أو منفّذ عتاد مخصص أو سير حوكمة مفروض بالكامل. راجع `docs/PARALLEL-RESEARCH-W8-W10.ar.md` ولوحة الحالة.

</div>


## Operation registry to test trace · ربط سجل العمليات بالاختبارات

A targeted source-to-test pass read the registered operation signatures in `src/nova/core.py`, `src/nova/numeric.py`, and `src/nova/int64.py`, then inspected the relevant bodies in `test_core.py`, `test_numeric.py`, `test_numeric_properties.py`, `test_i64.py`, `test_scan.py`, `test_spearman.py`, `test_adjusted.py`, `test_bootstrap.py`, `test_confirm.py`, and `test_split.py`. The bilingual trace distinguishes direct graph-operation evidence from helper-only coverage and explicitly lists cases not established by the reviewed tests. No runtime code changed and no tests were run in this documentation pass. W0 remains open. See `docs/OPERATION-REGISTRY-TEST-TRACE.md` and `docs/OPERATION-REGISTRY-TEST-TRACE.ar.md`.

<div dir="rtl" lang="ar">

أجرت هذه الجولة تتبعًا محددًا لسجلات العمليات في `src/nova/core.py` و`src/nova/numeric.py` و`src/nova/int64.py`، وراجعت أجسام الاختبارات المرتبطة بها. تميز الخريطة الثنائية اللغة بين اختبار عقدة العملية مباشرة واختبار دالة مساعدة فقط، وتسجل الحالات التي لم تثبتها الاختبارات التي تمت مراجعتها. لم يتغير كود التشغيل ولم تُشغّل اختبارات في هذه الجولة التوثيقية. يظل W0 مفتوحًا. راجع `docs/OPERATION-REGISTRY-TEST-TRACE.ar.md` والنسخة الإنجليزية.

</div>


## Operation-level graph tests added · إضافة اختبارات رسم على مستوى العمليات

A test-only expansion now adds direct graph-operation cases for checked i32 subtraction/multiplication/division/remainder, all three wrapping operations, all six i32 comparisons, boolean and/or/not truth tables, and true/false i32/bool selection. The cases compare the reference interpreter with the compiled Python backend. i64 comparisons and widening/narrowing casts now have direct boundary cases across both Python executors; browser receipt coverage for i64 comparisons/casts already exists in `test_browser_i64.py`. f64 subtraction and all six comparisons, f64 array ranking, Spearman correlation and standalone Spearman permutation tests, plus bootstrap correlation and mean-difference intervals now have graph-level coverage through both Python executors.

**CI verification succeeded** on workflow run `51681072647` for the tested code snapshot: Python 3.10, 3.12, and 3.13 each passed all 469 unit tests; interpreter and compiled Python conformance each passed 129/129; WASM passed 93/129 supported cases, with 36 unsupported cases skipped and 0 failures. The independent f64 oracle jobs passed on Ubuntu x64 and ARM64. The 20-case reproducibility experiment matched all paths, reproduced all 20 receipts, and rejected all 20 tampered results. Repository security/quality audit run `51681073048` also succeeded. Independent SplitMix64/statistics oracles for the helper calculations already exist in `tests/test_bootstrap_effects.py`; the new graph-level cases separately establish registered-operation dispatch, determinism, interval shape, and reference/compiled Python parity. No runtime implementation or NOVA semantics changed. W0 remains open for the additional review items listed in the operation trace; CI success is not full Stage 0 acceptance.

<div dir="rtl" lang="ar">

أُضيفت اختبارات مباشرة لعقد الرسم لعمليات i32 checked للطرح والضرب والقسمة والباقي، وعمليات wrapping الثلاث، ومقارنات i32 الست، وجداول حقيقة and/or/not، واختيار فرعي true/false لقيم i32 وbool. تقارن الحالات المفسّر المرجعي بمنفّذ Python المترجم. كما أضيفت حالات حدية مباشرة لمقارنات i64 وتحويلات التوسيع والتضييق عبر منفّذي Python؛ وكانت تغطية إيصالات المتصفح للمقارنات والتحويلات موجودة مسبقًا في `test_browser_i64.py`. وأصبحت عمليات طرح f64 ومقارناته الست، وترتيب مصفوفات f64 وارتباط Spearman واختبار تبديل Spearman المنفرد، وفواصل bootstrap للارتباط وفرق المتوسط، مختبرة على مستوى الرسم عبر منفّذي Python.

**نجحت مراجعة CI** على workflow run `51681072647` لنسخة الكود المختبرة: اجتاز Python 3.10 و3.12 و3.13 كل منها 469 اختبارًا وحدويًا؛ واجتاز المفسّر ومنفّذ Python المترجم المطابقة 129/129 لكل منهما؛ واجتاز WASM عدد 93/129 من الحالات المدعومة، مع تخطي 36 حالة غير مدعومة وصفر إخفاقات. نجحت مراجع f64 المستقلة على Ubuntu x64 وARM64. وفي تجربة قابلية إعادة الإنتاج ذات الحالات العشرين، طابقت كل المسارات، وأُعيد إنتاج الإيصالات العشرين، ورُفضت النتائج العشرين التي تم العبث بها. كما نجح فحص الأمن والجودة للمستودع في التشغيل `51681073048`. توجد بالفعل مراجع مستقلة تستخدم SplitMix64 وإحصاءات مستقلة لحساب الدوال المساعدة في `tests/test_bootstrap_effects.py`؛ وتضيف حالات الرسم الجديدة تحقق توجيه العمليات المسجلة والحتمية وشكل المجال وتكافؤ منفّذي Python المرجعي والمترجم. لم يتغير تنفيذ اللغة أو دلالات NOVA. يظل W0 مفتوحًا لبنود المراجعة الإضافية المذكورة في خريطة العمليات؛ نجاح CI ليس قبولًا كاملًا للمرحلة 0.

</div>



## Platform operations: scoped SQLite and effect checks

- **Discovered:** SQLite scope validation checked only the final component, had a check/open race, ignored SQLite sidecars and hard links, and some platform operations did not recheck grant authority. Several inputs lacked strict validation and network resources were not always closed on exceptions.
- **Implemented (verification pending):** PR #684 uses descriptor-relative no-follow traversal for SQLite, requires a single-link regular database file, rejects existing `-wal`/`-shm`/`-journal` sidecars, switches SQLite to in-memory journaling, rechecks every operation authority, bounds JSON/path/byte inputs, and closes sockets/HTTP resources in `finally` blocks.
- **Receipt isolation:** An internal replay marker selects deterministic in-memory substitutes for network, database, and concurrency effects, avoiding external host I/O during receipt creation/verification.
- **Evidence status:** Exact-head CI remains pending; descriptor-backed SQLite intentionally fails closed on unsupported hosts.

## Unequal-sample mean-difference work-budget undercount · نقص حساب ميزانية عمل فرق المتوسط للعينات غير المتساوية

**Finding:** `_work_units` used `len(args[0])` as the sample size for every resampling operation. However, `core.stats.permutation_test.mean_diff` shuffles the pooled samples, and `core.stats.bootstrap_ci.mean_diff` resamples each sample independently. Their work is proportional to `B * (len(x) + len(y))`, not `B * len(x)`. With unequal sample sizes, the interpreter therefore undercharged the optional `Budget.max_work` estimate and could accept work above the caller's stated budget.

**Correction:** `_work_units` now sums both sample lengths for these two registered operations while preserving the existing sample-size calculation for correlation, one-sample bootstrap, and scan operations. The numerical algorithms and returned values are unchanged; only budget enforcement for unequal-size mean-difference samples is stricter.

**Regression evidence added:** `tests/test_budget.py::MeanDifferenceWorkBudgetTests` checks exact pass/fail boundaries for both permutation and bootstrap mean-difference operations using samples of lengths 2 and 5. The tests account for node units, array elements, and `3 * (2 + 5)` resampling work units. CI is pending for this branch.

## Trace handler exceptions and partial host effects · استثناءات متعامل trace والآثار المضيفة الجزئية

`tests/test_effects.py::EffectHandlerFailureTests` now checks both Python executors: when the second host trace callback raises, execution aborts and the original exception propagates, while the first callback's already-performed host effect remains observable. This makes explicit that trace handlers are not transactional and that NOVA does not roll back external side effects. No new effect kind or runtime dispatch path was introduced.

## Bootstrap oracle evidence clarification · توضيح دليل مرجع Bootstrap

The existing `tests/test_bootstrap_effects.py` already compares `bootstrap_ci_corr` and `bootstrap_ci_mean_diff` against an independent SplitMix64/statistics implementation at 300 resamples. These are helper-level numerical oracle tests. The recently added `tests/test_numeric.py` graph cases separately establish operation dispatch, deterministic results, interval shape, and parity between the reference and compiled Python executors; they do not themselves call the independent oracle through a graph node. The operation trace and README now state this distinction accurately.


## Nested conditional-region execution budget undercount · نقص حساب ميزانية تنفيذ المناطق الشرطية المتداخلة

**Finding:** `execute_module` previously counted the direct nodes of a selected `core.region.if` branch in the current graph's local counters, then recursively executed that branch with a fresh `steps/work` pair. If the selected branch contained another conditional region, the nested selected graph's nodes were counted only in its own local counters and not in the run's total. Conditional regions allow up to 16 levels of nesting. Loop bodies also allow `core.region.if`, and their recursive execution used the same isolated-counter behavior. Therefore `max_steps` and `max_work` could be exceeded by actual executed nodes across nested regions.

**Correction:** a private run-scoped `_ExecutionBudgetState` now carries shared step/work counters through recursive region and loop-body execution. Each graph node charges those counters exactly when executed. Loop iteration pre-checks remain, and per-iteration `max_cells` behavior remains scoped to the existing body peak rather than accumulating results between iterations.

**Regression evidence added:** `tests/test_regions.py` verifies a nested conditional chain with 7 executed nodes (6 fails, 7 passes) and a loop body containing a selected conditional region with 19 executed nodes (18 fails, 19 passes), for both `max_steps` and `max_work`. CI is pending for this branch.



## Runtime sandbox meter and nested capability validation

- **Discovered:** Sandbox policy previously checked only top-level declarations, passed caller grants through unfiltered, and used static estimates instead of counters during execution. `allow_no_capabilities` was unused; negative meter charges could replenish budgets.
- **Implemented (verification pending):** PR #683 checks reachable conditional/loop graphs, filters grants, enforces the empty-capability setting, and passes a live meter into the interpreter for CPU, retained-result memory estimates, effect counts, and nesting depth. Budget charges reject booleans, negative, and non-integer values.
- **Boundary:** Metered memory is an estimate of retained runtime results; this is not OS-level process isolation or a hard cap on allocations made before a result is produced.
- **Additional CI finding:** The first regression run exposed a sandbox graph-selection mismatch for multi-graph modules (`Unknown graph None`). PR #683 now uses `core.default_graph_name`, matching the interpreter's `main`/first-graph rule.
- **Evidence status:** Exact-head CI remains pending.

## Receipt envelope accepted non-object forms · قبول أشكال غير كائنية داخل غلاف الإيصال

**Finding:** `verify_receipt` previously delegated the embedded `module` value to `load_module`, which intentionally accepts either a dict or JSON text. It also passed `inputs` through `dict(...)`, so a JSON array of key/value pairs could be coerced into an input mapping. A null `graph` selected the default graph, although receipts produced by `make_receipt` always store the resolved graph name. Finally, the verifier checked required digest values but ignored unknown digest keys. These paths allowed non-canonical receipt shapes to be reported as valid after their supplied digests were recomputed.

**Correction:** Python and browser receipt verification now require a non-empty string graph name; object values for `module`, `inputs`, `result`, and V0.2 `contracts`; and an exact digest-key set (`module/inputs/result` for V0.1, plus `contracts` for V0.2). The replay logic is otherwise unchanged.

**Regression evidence added:** `StrictNestedReceiptSchemaTests` covers V0.1 and V0.2 module-as-JSON-text, inputs-as-pair-array, null graph, unknown digest keys, and missing digest keys. `BrowserVerifierStrictNestedReceiptSchemaTests` checks the same malformed shapes against JavaScript and explicitly confirms that Python also rejects them. The malformed values are resealed when needed, so the tests exercise schema enforcement independently of checksum mismatch. CI is pending for this branch.

<div dir="rtl" lang="ar">

**الخلل:** كان `verify_receipt` يمرر حقل `module` إلى `load_module`، وهذه الدالة تقبل عمدًا قاموسًا أو نص JSON. كما كان يحول `inputs` عبر `dict(...)`، فيقبل قائمة JSON من أزواج المفتاح والقيمة بعد تحويلها ضمنيًا إلى قاموس. وكان `graph=null` يختار الرسم الافتراضي رغم أن `make_receipt` يخزن اسم الرسم الذي حُسم بالفعل. وأخيرًا كان المتحقق يفحص قيم البصمات المطلوبة لكنه يتجاهل المفاتيح الزائدة. سمحت هذه المسارات بقبول أغلفة إيصالات لا تطابق الشكل المعلن بعد إعادة حساب بصماتها.

**الإصلاح:** يشترط متحققا Python والمتصفح الآن اسم رسم نصيًا غير فارغ، وقيمًا كائنية لكل من `module` و`inputs` و`result` و`contracts` في V0.2، ومجموعة مفاتيح بصمات مطابقة تمامًا (`module/inputs/result` في V0.1، مع `contracts` في V0.2). لم يتغير منطق إعادة التنفيذ.

**أدلة الانحدار:** تغطي `StrictNestedReceiptSchemaTests` الإصدارين V0.1 وV0.2 في حالات الوحدة كنص JSON، والمدخلات كقائمة أزواج، واسم الرسم null، ومفاتيح البصمة الزائدة والمفقودة. ويختبر `BrowserVerifierStrictNestedReceiptSchemaTests` الأشكال المشوهة نفسها في JavaScript ويتأكد صراحةً من رفض متحقق Python لها أيضًا. تُعاد حساب البصمات عند الحاجة لكي تختبر الحالات فرض المخطط بصورة مستقلة عن اكتشاف بصمة قديمة غير متطابقة. CI لم يكتمل لهذا الفرع بعد.

</div>


**Duplicate-key parser differential:** Python CLI already rejects duplicate JSON object keys recursively via `_unique_json_object`. The browser's `JSON.parse` previously accepted duplicates using the last value. The raw browser receipt reader now scans JSON string tokens, decodes each candidate key, and rejects a repeated key in its containing object before number tagging and replay. Tests cover a repeated top-level `format` key and a repeated nested `inputs.x` key in the browser, plus the nested-key case in Python CLI. This scanner does not replace JSON parsing; the native parser still validates JSON grammar.

**اختلاف محلل المفاتيح المكررة:** كان Python CLI يرفض بالفعل مفاتيح كائن JSON المكررة بشكل تكراري عبر `_unique_json_object`، بينما كان `JSON.parse` في المتصفح يقبلها ويحتفظ بالقيمة الأخيرة. أصبح قارئ الإيصالات الخام في المتصفح يفحص مقاطع النصوص داخل JSON ويفك ترميز كل مفتاح محتمل، ثم يرفض تكراره داخل الكائن قبل وسم الأعداد وإعادة التنفيذ. تغطي الاختبارات تكرار مفتاح `format` في المستوى الأعلى وتكرار `inputs.x` داخل كائن متداخل في المتصفح، وكذلك المفتاح المتداخل في Python CLI. لا يحل هذا الفاحص محل محلل JSON؛ فما زال المحلل الأصلي يتحقق من قواعد JSON.


## Browser receipt prototype-key loss · فقدان مفاتيح prototype في متحقق الإيصالات بالمتصفح

**Finding:** the browser verifier built graph results and V0.2 contract-verdict maps with ordinary `{}` objects, then assigned names from the NOVA module as properties. NOVA's identifier grammar allows `__proto__`. Assigning that key to an ordinary object invokes the inherited prototype setter rather than creating the own data property Python's dict stores. For scalar outputs, the value can disappear; the V0.2 verdict map can likewise omit a legitimate ensure node. A forged receipt with a recomputed digest could therefore match the browser's truncated object while Python correctly rejects it.

**Correction:** the verifier now uses `Object.create(null)` for both dynamic maps. Canonical serialization still enumerates their own keys, and ordinary receipt output shape is unchanged.

**Regression evidence:** `tests/test_browser_prototype_keys.py` checks a valid and forged V0.1 receipt whose output name is `__proto__`, and a valid and forged V0.2 receipt whose ensure-node id is `__proto__`. Each forged receipt recomputes the affected digest; Python must reject it and JavaScript must return `failed`.

<div dir="rtl" lang="ar">

**الخلل:** كان متحقق المتصفح يبني نتائج الرسوم وخرائط أحكام العقود في V0.2 باستخدام كائنات عادية `{}`، ثم يعيّن أسماء من وحدة NOVA كخصائص لها. تسمح قواعد معرّفات NOVA بالاسم `__proto__`. يؤدي تعيين هذا المفتاح في كائن عادي إلى استدعاء setter الموروث الخاص بـprototype بدل إنشاء خاصية بيانات مملوكة مثل قاموس Python. لذلك قد تختفي قيمة مخرج عددي، وقد تُحذف عقدة ensure صحيحة من خريطة الأحكام. ويمكن لإيصال مزور ببصمة معاد حسابها أن يطابق الكائن المبتور في المتصفح بينما يرفضه Python بصورة صحيحة.

**الإصلاح:** أصبح المتحقق يستخدم `Object.create(null)` لكلا الخريطتين الديناميكيتين. يظل التسلسل المعياري يحصي المفاتيح المملوكة، ولا يتغير شكل الإيصالات العادية.

**دليل الانحدار:** يفحص `tests/test_browser_prototype_keys.py` إيصال V0.1 صحيحًا ومزورًا يكون اسم مخرجه `__proto__`، وإيصال V0.2 صحيحًا ومزورًا تكون فيه هوية عقدة ensure هي `__proto__`. يعيد كل إيصال مزور حساب البصمة ذات الصلة؛ ويجب أن يرفضه Python وأن يعيد JavaScript الحالة `failed`.

</div>

## Browser verifier omitted the module-wide node ceiling · غياب الحد الإجمالي لعقد الوحدة في متحقق المتصفح

**Finding:** Python's default Limits enforce three distinct structural ceilings: 64 graphs, 100,000 nodes per graph, and 250,000 nodes total across the module. The browser verifier matched the graph-count and per-graph ceilings but had no aggregate node counter. An untrusted receipt could therefore contain multiple individually valid large graphs whose combined node count exceeded Python's limit; the browser would proceed to validate/replay a larger module than the Python verifier accepts.

**Correction:** the browser verifier now sums node-array lengths across all module graphs and rejects totals above 250,000 before validating individual graph bodies. Malformed graph containers still fall through to the detailed graph validator; the aggregate scan counts only actual arrays.

**Regression evidence:** tests/test_browser_verifier.py::BrowserTotalModuleNodeLimitTests::test_total_nodes_across_graphs_cannot_exceed_python_default_limit constructs three graphs, each with 83,334 nodes (below 100,000 individually) and an aggregate above 250,000. The browser verifier must return failed with the aggregate-limit diagnostic. Python's default constant is Limits.max_total_nodes = 250_000; existing test_limits.py separately checks aggregate enforcement with a tight custom limit. CI is pending for this branch.

<div dir="rtl" lang="ar">

**الخلل:** تفرض حدود Python الافتراضية ثلاثة أسقف بنيوية منفصلة: 64 رسمًا، و100,000 عقدة لكل رسم، و250,000 عقدة إجمالًا في الوحدة. كان متحقق المتصفح يطابق حد عدد الرسوم والحد لكل رسم، لكنه لا يحسب المجموع الكلي. لذلك كان يمكن لإيصال غير موثوق أن يحتوي على عدة رسوم كبيرة، كل منها ضمن الحد الفردي، بينما يتجاوز مجموع عقدها حد Python؛ وكان المتصفح سيواصل التحقق أو إعادة التنفيذ على وحدة أكبر مما يقبله متحقق Python.

**الإصلاح:** يجمع متحقق المتصفح الآن أطوال مصفوفات العقد عبر جميع رسوم الوحدة ويرفض أي مجموع يتجاوز 250,000 قبل التحقق التفصيلي لأجسام الرسوم. تظل الحاويات المشوهة خاضعة لفحوص الرسم التفصيلية؛ فالمسح الإجمالي يحتسب المصفوفات الفعلية فقط.

**دليل الانحدار:** ينشئ الاختبار tests/test_browser_verifier.py::BrowserTotalModuleNodeLimitTests::test_total_nodes_across_graphs_cannot_exceed_python_default_limit ثلاثة رسوم، في كل منها 83,334 عقدة (أقل من 100,000 لكل رسم) ومجموع يتجاوز 250,000. يجب أن يعيد متحقق المتصفح failed مع تشخيص تجاوز الحد الإجمالي. الثابت الافتراضي في Python هو Limits.max_total_nodes = 250_000؛ كما يفحص test_limits.py فرض المجموع الكلي باستخدام حد مخصص صغير. CI لم يكتمل لهذا الفرع بعد.

</div>

## Browser verifier used UTF-16 units for identifier limits · استخدام وحدات UTF-16 بدل نقاط Unicode في حدود المعرّفات

**Finding:** Python validates graph-name and node-id length with `len(str)`, which counts Unicode code points. The browser verifier used JavaScript `String.length`, which counts UTF-16 code units. For supplementary-plane characters such as emoji, one Python character occupies two JavaScript code units. Thus a 129-code-point graph name or node ID passed Python's 256-character limit but failed the browser's 256-unit check. The current Core Graph validation does not impose an ASCII-only grammar for JSON graph names or node IDs; NOVA Text's ASCII identifier grammar is a separate frontend constraint.

**Correction:** the browser now uses `Array.from(value).length` for graph names and node IDs, matching Python code-point counting, including supplementary-plane characters and unpaired surrogates as individual code points.

**Regression evidence:** `tests/test_browser_verifier.py::BrowserUnicodeIdentifierLengthTests` creates valid Python receipts with a 129-character supplementary-plane graph name and, separately, a 129-character supplementary-plane node ID. Python and browser verification must both accept each receipt. CI is pending for this branch.

<div dir="rtl" lang="ar">

**الخلل:** يتحقق Python من طول اسم الرسم ومعرّف العقدة باستخدام `len(str)`، وهو يعد نقاط Unicode. أما متحقق المتصفح فكان يستخدم `String.length` في JavaScript، وهي تعد وحدات UTF‑16. بالنسبة إلى رموز خارج BMP مثل emoji، يشغل المحرف الواحد نقطـة Unicode واحدة في Python ووحدتين في JavaScript. لذلك كان اسم رسم أو معرّف عقدة بطول 129 نقطة ينجح ضمن حد Python البالغ 256 محرفًا، لكنه يفشل في فحص المتصفح البالغ 256 وحدة. لا يفرض تحقق Core Graph الحالي قواعد ASCII فقط على أسماء الرسوم أو معرّفات العقد في JSON؛ فقواعد NOVA Text ذات المعرّفات ASCII قيد منفصل خاص بواجهة النص.

**الإصلاح:** يستخدم المتصفح الآن `Array.from(value).length` لأسماء الرسوم ومعرّفات العقد، بما يطابق عدّ Python لنقاط Unicode، بما في ذلك المحارف خارج BMP والـsurrogates المنفردة بوصف كل منها نقطة واحدة.

**دليل الانحدار:** ينشئ `tests/test_browser_verifier.py::BrowserUnicodeIdentifierLengthTests` إيصال Python صالحًا باسم رسم من 129 محرفًا خارج BMP، وإيصالًا آخر بمعرّف عقدة بالطول نفسه. يجب أن يقبل متحقق Python والمتصفح الإيصالين. CI لم يكتمل لهذا الفرع بعد.

</div>

## Experiment/Finding schema validator · مدقق مخطط التجربة والنتيجة

**Implemented:** `src/nova/experiment.py` defines strict `nova.experiment/0.1` and `nova.finding/0.1` document validators (`read_experiment`, `read_finding`, `validate_experiment`, `validate_finding`) and the `nova-experiment` CLI. Experiments require a hypothesis, explicit null model, preregistered `alpha`, test, permutations and seed, hashed data references, and a comparison family with `bonferroni` or `benjamini-hochberg` correction. Findings bind the exact canonical experiment digest, require `testCount` matching the family and tests, recompute and require the declared corrected p-values, and enforce fail-closed status rules: `supported` needs a corrected p-value at or below alpha, `refuted` must not have one, and every reviewed status needs its experiment. Duplicate/forbidden JSON keys, non-finite numbers, unknown fields, deep nesting and oversized documents are rejected.

**Boundary:** this is schema and consistency validation only. It does not run the experiment, prove the hypothesis, replace replay, or provide theorem proving. Evidence: `tests/test_experiment.py` (20 tests); command `python -m unittest discover -s tests -p test_experiment.py -v`.

<div dir="rtl" lang="ar">

**تم التنفيذ:** يعرّف `src/nova/experiment.py` مدققات صارمة لمستندات `nova.experiment/0.1` و`nova.finding/0.1` (`read_experiment` و`read_finding` و`validate_experiment` و`validate_finding`) وأمر `nova-experiment`. تتطلب التجربة فرضية ونموذجًا صفريًا صريحًا، وقيم `alpha` والاختبار والتبديلات والبذرة المسجلة مسبقًا، ومراجع بيانات مبصومة، وعائلة مقارنات بتصحيح `bonferroni` أو `benjamini-hochberg`. تربط النتيجة بصمة التجربة القانونية الدقيقة، وتتطلب `testCount` مطابقًا للعائلة والاختبارات، وتعيد حساب قيم p المصححة المعلنة وتشترطها، وتفرض قواعد حالة رافعة للفشل: تحتاج `supported` إلى قيمة p مصححة عند alpha أو أقل، ويجب ألا تحتوي `refuted` على واحدة، وكل حالة مراجعة تحتاج تجربتها. تُرفض مفاتيح JSON المكررة أو المحظورة والأعداد غير المنتهية والحقول غير المعروفة والتداخل العميق والمستندات المفرطة الحجم.

**الحدود:** هذا تحقق من المخطط والاتساق فقط. لا يشغّل التجربة ولا يثبت الفرضية ولا يستبدل إعادة التشغيل ولا يقدم إثباتًا آليًا. الدليل: `tests/test_experiment.py` (20 اختبارًا)؛ الأمر `python -m unittest discover -s tests -p test_experiment.py -v`.

</div>

## Historical Autopilot provider availability — 2026-12-29

- Workflow `.github/workflows/autopilot.yml` is enabled (`state: active`) and has an hourly schedule plus manual dispatch.
- Historical scheduled run [52528623715](https://github.com/md1god/NOVA/actions/runs/52528623715) completed with a provider-preflight failure before any roadmap task started; it is not the current run.
- The run enumerated 17 candidate models; only `groq/openai/gpt-oss-120b` remained usable. The quorum is three models: one author and two independent reviewers.
- Observed provider failures: Gemini quota exhausted; Groq Qwen daily token quota exhausted; OpenRouter and Mistral upstream/server errors; OpenCode free-tier limits and unavailable/server-error models. `CODEX_AUTH_JSON` was not configured, so Codex subscription models were not available.
- No task was started or merged by this run. The independent-review quorum was not reduced, and the workflow was not disabled.
- This is an external provider-capacity/configuration blocker, not a NOVA unit-test or conformance failure. Retry after provider quotas recover or additional usable provider/model capacity is configured.

## Autopilot gates · بوابات الأتمتة

**Implemented:** `tools/autopilot.py` merges model-written changes only after deterministic gates (task-owned paths, protected `.github/`, `spec/`, `docs/spec/` and autopilot files, no lost tests or assertions, no new skips, a new test for every code change and code task, no secret values), local tests and conformance, model review and full CI. `tests.yml` now deploys Pages only from `main`, so a manual CI run on a side branch cannot publish it.

**Boundary:** evidence is `tests/test_autopilot.py`, which uses stand-ins for OpenCode and `gh`. The gates cannot detect a weakened assertion that keeps the same line count, or a wrong result that the tests and reviewers miss. This is not a sandbox: agents and the code they write run on the Actions runner.

<div dir="rtl" lang="ar">

**تم التنفيذ:** لا يدمج `tools/autopilot.py` تغييرات النماذج إلا بعد بوابات حتمية (ملفات المهمة فقط، وحماية `.github/` و`spec/` و`docs/spec/` وملفات الأتمتة، وعدم نقص الاختبارات أو التأكيدات، وعدم إضافة تخطٍّ، واشتراط اختبار جديد لكل تغيير في الكود ولكل مهمة برمجية، وعدم ظهور قيم سرية)، ثم الاختبارات والمطابقة ومراجعة النماذج وCI الكامل. وصار `tests.yml` ينشر على Pages من `main` فقط.

**الحدود:** الدليل هو `tests/test_autopilot.py` ببدائل عن OpenCode و`gh`. لا تكشف البوابات تأكيدًا أُضعف مع بقاء عدد الأسطر، ولا نتيجة خاطئة تفوت الاختبارات والمراجعين. وهذا ليس صندوق عزل: الوكلاء وكودهم يعملون على مشغّل Actions.

</div>

**Live run, 2026-12-26:** the first Actions run passed the preflight but merged nothing: no model key secret reached it, and the free OpenCode models changed no file, several within two seconds. The autopilot now probes every model first and logs why one is dropped.

<div dir="rtl" lang="ar">

**تشغيل حي، 2026-12-26:** نجح الفحص المبدئي في أول تشغيل على Actions لكنه لم يدمج شيئًا: لم يصل إليه أي مفتاح نموذج، ولم تغيّر نماذج OpenCode المجانية أي ملف، وبعضها انتهى خلال ثانيتين. صارت الأتمتة تجرّب كل نموذج أولًا وتسجّل سبب استبعاده.

</div>

**Found and fixed, 2026-12-26:** `find_models` accepted only `provider/model`, so every `provider/vendor/model` name (all OpenRouter and Groq entries) was silently skipped. A file rejected by a gate also stayed staged and failed every later attempt. Regression tests: `test_model_ids_with_two_slashes_are_found`, `test_rejected_files_do_not_poison_the_next_attempt`.

<div dir="rtl" lang="ar">

**خطآن اكتُشفا وصُحّحا، 2026-12-26:** كانت `find_models` تقبل صيغة `provider/model` فقط، فأُهملت بصمت كل أسماء `provider/vendor/model` (كل نماذج OpenRouter وGroq). كما كان الملف المرفوض يبقى مرحّلًا فيُفشل كل محاولة لاحقة. اختبارا الانحدار مذكوران أعلاه.

</div>

**Review gate restored, 2026-12-26:** for a few hours `main` allowed an autopilot change to merge with no review when no other model was available. Now at least one approval from a model other than the author is required (`tests/test_autopilot_review.py`). A model review is still not a proof of correctness.

<div dir="rtl" lang="ar">

**إعادة بوابة المراجعة، 2026-12-26:** لساعات كان `main` يسمح بدمج تغيير من الأتمتة بلا مراجعة إذا لم يتوفر نموذج آخر. صارت موافقة نموذج غير الكاتب شرطًا (`tests/test_autopilot_review.py`). ومراجعة النموذج ليست برهانًا على الصحة.

</div>

**Speed over redundancy, 2026-12-26:** the workflow now asks for one independent approval, not two. The author still cannot review itself, and tests, conformance and full CI are unchanged.

<div dir="rtl" lang="ar">

**السرعة بدل التكرار، 2026-12-26:** يطلب الـworkflow الآن موافقة مستقلة واحدة بدل اثنتين. لا يزال الكاتب لا يراجع نفسه، ولم تتغير الاختبارات والمطابقة وCI الكامل.

</div>

## Finding replay: one statistical producer per comparison · إعادة تشغيل النتائج: منتِج إحصائي واحد لكل مقارنة

**Regression coverage strengthened.** The archive-backed Finding replay path re-executes source-bound receipts and recomputes the canonical Finding. Evidence binding must not reuse one statistics node's result for two preregistered comparisons, even where two graph output names alias the same producer. The regression test `tests/test_s4_3_finding_replay.py::test_same_test_node_cannot_count_twice_through_output_aliases` locks this invariant. This PR restores that stronger case alongside the existing data-digest, operation, permutation/seed, and inconclusive-status checks; it does not add a new replay engine.

**Boundary:** this prevents evidence double-counting through output aliases, but caller-declared graph-output bindings still require independent review. Reproducibility does not establish scientific truth, prove preregistration timing, or authenticate source authorship.

<div dir="rtl" lang="ar">

**تعزيز تغطية الانحدار.** يعيد مسار إعادة تشغيل النتائج المؤرشفة تنفيذ الإيصالات المرتبطة بالمصدر ويحسب النتيجة القانونية من جديد. يجب ألا تعيد روابط الأدلة استخدام نتيجة عقدة إحصائية واحدة لمقارنتين مسجلتين مسبقاً، حتى لو كان اسما مخرجين مختلفين يشيران إلى المنتِج نفسه. يثبت اختبار الانحدار `tests/test_s4_3_finding_replay.py::test_same_test_node_cannot_count_twice_through_output_aliases` هذا الشرط. يعيد هذا الـPR الاختبار الأقوى إلى جانب اختبارات بصمة البيانات والعملية الإحصائية والتبديلات والبذرة وحالة النتيجة غير الحاسمة؛ ولا يضيف محرك إعادة تشغيل جديداً.

**الحدود:** يمنع هذا احتساب الدليل مرتين عبر أسماء المخرجات المستعارة، لكن روابط أسماء مخرجات الرسم التي يحددها المستدعي ما زالت تحتاج مراجعة مستقلة. قابلية إعادة التشغيل لا تثبت الحقيقة العلمية، ولا تثبت أن التسجيل المسبق سبق رؤية البيانات، ولا توثق هوية مصدر البيانات أو المؤلف.

</div>

## WebAssembly batch payload bounds · حدود حمولة دفعات WebAssembly

**Finding and correction; CI pending.** `run_batch` accepted an arbitrary number of `WasmProgram` jobs and built one base64/JSON payload for Node without bounding the total binary size or signature metadata. A caller could therefore cause avoidable host-memory amplification before the existing 300-second subprocess timeout became relevant. The runner now validates batch structure before looking up Node or constructing payloads, with limits of 1,024 jobs, 16 MiB combined WASM binaries, and 250,000 combined input/output/error-site entries. Malformed signatures and non-mapping inputs fail with controlled `NovaError`; an empty batch returns immediately without launching Node.

**Regression evidence:** `tests/test_wasm.py::WasmBatchResourceLimitTests` covers empty batches, job-count and total-binary limits before Node lookup, and malformed unhashable signature types. Existing 900-job differential testing remains below the new job ceiling.

**Boundary:** these limits bound host-side batch materialization, not execution time/memory inside an untrusted Node process. As the module documentation already states, this WASM runner is not a sandbox; hostile modules require an external isolation boundary.

<div dir="rtl" lang="ar">

**الخلل والإصلاح؛ وCI لم يُحسم بعد.** كان `run_batch` يقبل عدداً غير محدود من مهام `WasmProgram` وينشئ حمولة واحدة بصيغتي base64 وJSON لإرسالها إلى Node دون حد لإجمالي حجم الثنائيات أو بيانات التواقيع. لذلك كان يمكن لمستدعٍ أن يتسبب في تضخيم غير ضروري لذاكرة المضيف قبل أن تصبح مهلة العملية البالغة 300 ثانية ذات صلة. أصبح المشغّل يتحقق من بنية الدفعة قبل البحث عن Node أو إنشاء الحمولة، مع حدود قدرها 1,024 مهمة و16 MiB لإجمالي ثنائيات WASM و250,000 مدخل إجمالي للمدخلات والمخرجات ومواقع الأخطاء. تُرفض التواقيع المشوهة والمدخلات التي ليست Mapping عبر `NovaError` مضبوط؛ وتُعاد قائمة فارغة فوراً للدفعة الفارغة دون تشغيل Node.

**دليل الانحدار:** يغطي `tests/test_wasm.py::WasmBatchResourceLimitTests` الدفعات الفارغة وحد عدد المهام وحد الحجم الكلي للثنائيات قبل البحث عن Node وأنواع التواقيع المشوهة غير القابلة للتجزئة. ويظل اختبار المقارنة التفاضلية القائم ذو 900 مهمة ضمن الحد الجديد.

**الحدود:** تقيد هذه الأسقف بناء حمولة الدفعة على المضيف، لكنها لا تعزل التنفيذ داخل عملية Node غير موثوقة ولا تضمن حداً لذاكرتها أو زمنها. وكما توضح وثيقة الوحدة، مشغّل WASM هذا ليس صندوق عزل؛ فالبرامج العدائية تحتاج إلى حد عزل خارجي.

</div>


## JSON pre-parse and NOVA Text allocation limits · حدود JSON وNOVA Text قبل التخصيص

**Finding and correction.** Several JSON entry points previously constructed Python/JavaScript objects before applying semantic limits. Compact, token-dense JSON could therefore expand into a large object graph before rejection. NOVA Text also split array literals before checking the Core element ceiling, creating avoidable temporary allocations. A shared preflight in `src/nova/json_limits.py` now counts lexical JSON tokens before object construction and rejects inputs above 500,000 tokens. It is used for Core modules, receipts, both NOVA CLI input paths, experiment documents, OBS archives, and conformance sidecars/inline inputs. The deterministic task orchestrator and standalone independent receipt verifier use equivalent local scanners; the latter continues to operate without importing the NOVA package. The browser verifier applies the same token ceiling before `JSON.parse`.

**Additional bounds.** The independent verifier caps each receipt at 64 MiB and directory scans at 10,000 files. OBS retains its 64 MiB archive, 10,000-record, 1 MiB-per-record, and 24-level nesting limits, while its depth walk now uses temporary memory proportional to nesting depth. NOVA Text caps source input at 64 MiB and 250,000 physical lines, flat array literals at 1,000,000 elements, and node calls at 64 arguments before temporary splitting; nested array literals are rejected because Core v0.1 supports flat arrays only.

The shared preflight now independently enforces `MAX_JSON_CHARS = 16 MiB` and `MAX_JSON_DEPTH = 128` before Python object construction. Closing `]`/`}` delimiters are recognized even immediately after primitive values, so sibling containers decrement depth correctly instead of being swallowed into the preceding token. Regression cases cover a balanced pair of nested arrays under a patched depth ceiling and a single overlong string rejected before `json.loads`.

**Regression evidence.** The changes are covered by `tests/test_json_preflight.py`, `tests/test_obs_resource_limits.py`, `tests/test_text.py`, `tests/test_conformance_suite.py`, `tests/test_nova_orchestrator.py`, `tests/test_independent_verifier.py`, and `tests/test_browser_verifier.py`. The scanner tests include pretty-printed JSON and escaped quotes, separators, brackets, braces, backslashes, and whitespace inside strings.

**Boundary.** A token ceiling is a structural resource bound, not a complete memory/RSS guarantee or a sandbox. Parsed objects, strings, and downstream validation still consume memory; authenticity and source trust are separate concerns.

<div dir="rtl" lang="ar">

**الخلل والإصلاح.** كانت بعض مداخل JSON تنشئ كائنات Python أو JavaScript قبل فرض الحدود الدلالية. لذلك كان من الممكن لملف صغير كثيف الرموز أن يتحول إلى بنية كائنات كبيرة قبل رفضه. كما كان NOVA Text يقسم المصفوفات إلى أجزاء قبل فحص حد عناصر Core، ما ينشئ تخصيصات مؤقتة لا داعي لها. أصبح الفحص المشترك في `src/nova/json_limits.py` يعد الرموز المعجمية قبل إنشاء الكائنات ويرفض ما يتجاوز 500,000 رمز. ويُستخدم في وحدات Core والإيصالات ومساري مدخلات CLI ومستندات التجارب وأرشيف OBS وملفات المطابقة. وتستخدم أداة تنسيق المهام والمدقق المستقل للإيصالات فاحصين محليين مكافئين، مع استمرار استقلال المدقق عن حزمة NOVA. كما يطبق متحقق المتصفح الحد نفسه قبل `JSON.parse`.

**حدود إضافية.** يحد المدقق المستقل كل إيصال إلى 64 MiB ومسح المجلدات إلى 10,000 ملف. ويحتفظ OBS بحدود 64 MiB للأرشيف و10,000 سجل و1 MiB للسجل و24 مستوى للتداخل، بينما يستخدم فحص العمق ذاكرة تتناسب مع عمق التداخل. ويحد NOVA Text المصدر إلى 64 MiB و250,000 سطر فعلي والمصفوفات المسطحة إلى مليون عنصر واستدعاءات العقدة إلى 64 وسيطاً قبل تقسيم النصوص المؤقتة؛ وتُرفض المصفوفات المتداخلة لأن Core v0.1 يدعم المصفوفات المسطحة فقط.

يفرض الفحص المشترك أيضًا `MAX_JSON_CHARS = 16 MiB` و`MAX_JSON_DEPTH = 128` قبل إنشاء كائنات Python. ويتعرف الماسح إلى أقواس الإغلاق `]` و`}` حتى عند مجيئها مباشرة بعد قيمة بدائية، كي يُنقص العمق عند الانتقال بين الحاويات الشقيقة بدل ابتلاع القوس ضمن الرمز السابق. وتشمل اختبارات الانحدار مصفوفتين متوازنتين تحت حد عمق مختبر ونصًا منفردًا يتجاوز حد الحجم ويُرفض قبل `json.loads`.

**دليل الانحدار.** تغطي التغييرات اختبارات `tests/test_json_preflight.py` و`tests/test_obs_resource_limits.py` و`tests/test_text.py` و`tests/test_conformance_suite.py` و`tests/test_nova_orchestrator.py` و`tests/test_independent_verifier.py` و`tests/test_browser_verifier.py`. وتشمل اختبارات الماسح JSON المنسقاً على أسطر متعددة والاقتباسات المهروبة والفواصل والأقواس والشرطات العكسية والمسافات البيضاء داخل النصوص.

**الحدود.** سقف الرموز حد بنيوي للموارد، وليس ضماناً كاملاً لاستهلاك الذاكرة أو صندوق عزل. فالكائنات والنصوص والتحقق اللاحق تستهلك الذاكرة، كما أن إثبات الأصالة والثقة بالمصدر مسألتان منفصلتان.

</div>


## Shared JSON preflight: depth and total text size

- **Discovered:** Token-count limiting alone did not bound deep nesting or very large single-string tokens before object construction.
- **Implemented (verification pending):** PR #681 adds a maximum nesting depth of 128 and text length of 16 MiB while preserving the 500,000-token ceiling.
- **Regression coverage:** Deep arrays and oversized single-string payloads are rejected during preflight.
- **Evidence status:** Exact-head CI remains pending.

## Autopilot stall under CI isolation · توقف الـautopilot مع العزل

**Finding.** After agents moved to separate Linux users, the timeout's `killpg` from the runner could not signal them. A hung model held the run until it gave up by itself: in runs 52025512617 and 52032061270 the model probes ended after about 2 h and 68 min, past `--max-minutes 60`, so 125 tasks stayed waiting, nothing was attempted, and the job was green. Reproduced locally: a 3 s limit returned after 25 s; after the fix it returns after 3 s.

**Limit.** This restores scheduling; it does not show that any model can complete a given task.

<div dir="rtl" lang="ar">

**الخلل.** بعد نقل الوكلاء إلى مستخدمين منفصلين، لم يعد `killpg` من المشغّل يصل إليهم. فظل النموذج المعلّق يحجز التشغيل حتى يستسلم من نفسه: في التشغيلين 52025512617 و52032061270 انتهى فحص النماذج بعد نحو ساعتين و68 دقيقة، متجاوزًا `--max-minutes 60`، فبقيت المهام الـ125 منتظرة، ولم تُحاوَل أي مهمة، وظهرت الوظيفة خضراء. أُعيد إنتاج الخلل محليًا: مهلة 3 ثوانٍ عادت بعد 25 ثانية، وبعد الإصلاح تعود بعد 3 ثوانٍ.

**الحدود.** هذا يعيد الجدولة إلى العمل، ولا يثبت أن أي نموذج قادر على إنجاز مهمة بعينها.

</div>

## Units and capability cleanup: audit findings · الوحدات وتحرير الصلاحيات

**Finding.** Reproduced by `tests/test_units_audit.py` (the tests failed before the fix): `Quantity(2, u) == Quantity(3, u)` for a huge scale; a same-unit conversion could return `inf`; tiny uncertainties became 0 and huge ones raised Python errors; `True` was a dimension exponent; hashed values were mutable; a capability created `closed` was still usable; a release that failed once was never retried; the CLI did not release its grants.

**Limits.** Equality allows 4 ulp of rounding, so it is not transitive at that edge. Results are still f64. Arithmetic is exact only up to the single final rounding of each value; uncertainty stays first-order and assumes independent errors.

<div dir="rtl" lang="ar">

**الخلل.** أُعيد إنتاجه في `tests/test_units_audit.py` (فشلت الاختبارات قبل الإصلاح): مساواة كميتين مختلفتين عند معامل ضخم، وتحويل للوحدة نفسها يعيد `inf`، وعدم يقين صغير يصير صفرًا وكبير يرمي خطأ Python، و`True` أس بُعدي، وقيم قابلة للـhash تتغيّر، وصلاحية مُنشأة مغلقة تظل صالحة، وتحرير فشل مرة لا يُعاد، وCLI لا يحرّر ما منحه.

**الحدود.** المساواة تسمح بتقريب 4 ulp فليست متعدية عند تلك الحافة. النتائج تظل f64، والحساب دقيق حتى تقريب واحد أخير لكل قيمة، وعدم اليقين من الرتبة الأولى ويفترض استقلال الأخطاء.

</div>



## CapabilityGrant expiry and attenuation

- **Discovered:** An expiring grant previously allowed access when `now_ms` was omitted; attenuation could accept `True` as an expiry timestamp.
- **Implemented (verification pending):** PR #679 fails closed without a valid integer clock and validates the attenuated result. Regression tests cover missing-clock and boolean/negative expiry cases.
- **Evidence status:** Exact-head CI remains pending.

## Scoped capability-grant expiry and attenuation · صلاحيات محددة النطاق وانتهاء المهلة

- **Implemented:** `CapabilityGrant` validates non-empty identity/kind/scope and non-negative integer expiry. For expiring grants, `allows()` fails closed unless `now_ms` is an actual integer (not `bool`) and the current time is not later than the inclusive expiry boundary.
- **Attenuation:** a derived grant may preserve or narrow the scope and preserve or shorten expiry; widening scope or extending expiry is rejected. The derived record is validated before it is returned, preventing Python's bool-is-int behavior from admitting a boolean expiry.
- **Regression evidence:** `tests/test_capabilities.py` covers missing/boolean clock values, the inclusive expiry instant, attempted scope/deadline widening, and invalid boolean/negative derived expiry.
- **Boundary:** this immutable grant helper is not by itself a complete runtime authorization system or a process sandbox. Exact-head CI evidence is tracked on PR #679.

## Engineering batches · دفعات الهندسة

| Batch | Files inspected | Coverage | Defects fixed | CI / security results | Last commit | Next batch |
|---|---|---:|---|---|---|---|
| 0 — PR #262 closure | `tests/test_browser_arrays.py`, `web/nova-verify.mjs`, `README.md`, `docs/FEATURE-STATUS.json`, `docs/support-matrix.md`, related PR diff and workflow/check definitions | 6/6 changed files in PR diff reviewed; not a whole-repository coverage claim | Corrected double-escaped NOVA Text fixture newlines in `test_dot_browser_rejects_resealed_invalid_operands`; original failure was a parser fixture error, not a verifier implementation failure | Run `52062225110` on final PR head: Python 3.10/3.12/3.13 and x64/ARM64 f64 oracle SUCCESS; read-only PR security audit and GitGuardian SUCCESS; general quality audit skipped by condition. PR #262 merged as `5614987f66ee5149a79345bb1ddbc9daa2fc3627`. | `5614987f66ee5149a79345bb1ddbc9daa2fc3627` (squash merge) | Batch 2: the two scoped `src/` defects and regression tests |


| 1 — `.github/workflows/` | 7/7 workflow files: autopilot, stale-test drain, merged-branch prune, Dependabot prune, maintenance trigger, macOS f64 oracle, primary tests/Pages deploy | 100% of this directory's workflow files | No confirmed defect requiring a code change. Reviewed triggers, concurrency, job conditions, least-privilege permissions, pinned action SHAs, token persistence, secrets exposure, cancellation/deletion guards, test matrix, deployment gating, and external reusable workflow pin. Not changing workflow behavior without a reproducible defect. | Final PR-head run `52062225110`: Python 3.10/3.12/3.13 and x64/ARM64 f64 oracle SUCCESS; deploy and general quality audit skipped by workflow conditions. | `17f1de2a4785cd42c857e9bb104a60540638f5a4` (journal checkpoint on PR head) | Batch 2: two scoped `src/` defects |

### PR #262 — final state evidence · أدلة الحالة النهائية

- PR: [#262](https://github.com/md1god/NOVA/pull/262), merged.
- Squash merge commit: `5614987f66ee5149a79345bb1ddbc9daa2fc3627`.
- Final required matrix on PR head: Python 3.10, 3.12, 3.13 and f64 oracle Ubuntu x64/ARM64 all SUCCESS. Read-only PR security audit and GitGuardian SUCCESS. General security/quality audit SKIPPED by workflow condition.
- PR state was verified as `closed`, `merged=true`; no open PR remains for #262.


## Batch 2 — scoped source fixes on main · إصلاحات المصدر المحددة

**Base:** `main` at `5614987f66ee5149a79345bb1ddbc9daa2fc3627`. No new branch was created; all code and tests were committed directly to `main`.

- `src/nova/conformance.py`: fixture-load error handling now catches `NovaError` from JSON token preflight, prints the controlled `Cannot load fixtures: ...` message, and returns exit status 2.
- `tests/test_conformance.py`: regression forces `nova.json_limits.MAX_JSON_TOKENS=2` and asserts status 2, diagnostic output, and no traceback.
- `src/nova/archive.py`: `_check_f64_array_source` now traverses lists with one iterator per nesting level rather than eagerly materializing a tuple and location string for every child. Scalar/non-list handling and `_finite_f64` validation remain intact.
- `tests/test_archive_bridge.py`: regression bounds temporary traced allocation for a prebuilt 20,000-element list to below 512 KiB, and verifies nested invalid-value location reporting.

**Code/test commits:** `768a5871cde2ec0b83c4f139b7f05cc88e033a31`, `f14f5218cfcbee396d3262f6b9175782e2d9b1f9`, `7fefa6bc1d16c57834017ebbda5d6eae631aa76e`.

**CI evidence at the time of this ledger update:** run `52063618298` targets code/test commit `7fefa6b`. Both independent f64 oracle jobs (Ubuntu x64 and ARM64) completed SUCCESS; Python 3.10, 3.12 and 3.13 unit-test jobs were still IN_PROGRESS when checked. Earlier intermediate runs for superseded commits were cancelled by the subsequent direct-to-main commits and are not counted as failures of the final code/test commit. The final ledger-only commit below triggers a fresh main CI run; report its result separately rather than assuming success.

### Remote branch inventory at this checkpoint

| Remote branch | Head | PR state | Action |
|---|---|---|---|
| `main` | `7fefa6bc1d16c57834017ebbda5d6eae631aa76e` | active default branch | retained |
| `test/archive-path-token-bound` | `5ff1875b0324bfb26640b30cb87e560869264f2c` | PR #261 closed, not merged | retained and listed as unmerged |
| `test/browser-dot-parity` | `390c31a8f859be42bba551c718976fbd2ef78a4b` | PR #260 closed, not merged | retained and listed as unmerged |

Merged branch `fix/browser-dot-parity` is already absent from the remote branch list; `fix/archive-path-token-bound` is also absent. No branch deletion was needed or performed in this batch. The two remaining `test/*` branches are closed/unmerged, not merged branches, so they are explicitly retained rather than silently discarded.

**Next:** do not open a branch. Confirm the final main CI run for the ledger head, then continue only with the next explicitly authorized scope.


## Main-only execution checkpoint · نقطة تحقق main فقط (2026-12-27)

**Observed before any new source edits:** remote branch inventory returned exactly one branch, `main`, at `c35088034c1abe97da8e9a885633a1ff2a30be87`. The user confirmed that `test/browser-dot-parity` and `test/archive-path-token-bound` were manually deleted; the live GitHub branch listing independently confirms neither exists. Open pull requests: none (GitHub `pulls?state=open` returned an empty list). No side branch or PR was created by this session.

**CI state observed before new source edits:** workflow run `52063618298` (`tests.yml`, code/test head `7fefa6bc1d16c57834017ebbda5d6eae631aa76e`) is still `in_progress`. Jobs: Python 3.10 SUCCESS, Python 3.12 SUCCESS, Python 3.13 IN_PROGRESS; Ubuntu x64 and ARM64 f64 oracle jobs SUCCESS. Thus the 3.13 matrix result is not yet established. On the current ledger head `c35088034c1abe97da8e9a885633a1ff2a30be87`, the latest workflow listing also shows scheduled NOVA autopilot run `52064381488` as PENDING with no jobs returned yet. No other open PR checks were reported because there are no open PRs. Do not describe the pending/in-progress jobs as passed.

**Scope boundary:** this checkpoint records the actual GitHub branch/PR inventory and observed CI states only. It is not a claim that the repository is complete or that the pending CI has passed. Next action: recheck run `52063618298` until Python 3.13 reaches a terminal result, and inspect the pending scheduled run if it starts; then select one independently confirmed code issue for the next small batch.


### Follow-up verification and bounded source inspection · متابعة التحقق وفحص مصدر محدود (2026-12-27)

- Re-read job logs for run `52063618298`: Python 3.10 and 3.12 each completed successfully with 1,128 unit tests; both report 97/140 WASM conformance cases supported and 43 explicitly skipped as unsupported, with 0 failures. Their jobs are SUCCESS. Python 3.13 remains IN_PROGRESS on the same run; x64 and ARM64 f64 oracle jobs are SUCCESS. No claim is made for the unfinished 3.13 job.
- The scheduled Autopilot run `52064381488` remains PENDING and currently returns no jobs. It is not a test-matrix result and has not been represented as one.
- Scoped source inspection in this pass: `src/nova/json_limits.py` and `tests/test_json_preflight.py` only. The scanner's malformed-input handling is intentionally delegated to `json.loads`, while the preflight bounds token scanning before object construction; no reproducible correctness or security defect was established from this inspection. No source/test edits were made on that basis.
- Branch/PR inventory remains as recorded above: only `main` is present remotely; no open PRs. No side branches or PRs were created.

**Next action:** recheck Python 3.13 job `160982088893` and scheduled run `52064381488`; only then close this verification checkpoint or record the exact failure. Continue source work only when a specific defect is reproduced with a focused regression test.


## Autonomous engineering checkpoint · نقطة تحقق هندسية مستقلة (2026-12-27)

**Repository discovery**
- Verified default branch: `main`, head before this checkpoint: `2bd546f4a115d847a3cd9336373f6ce190fe7b81`.
- Recursive Git tree: 488 entries, 461 files, 27 directories; 139 Python files, 7 JavaScript files, 103 test files, and 66 files under `docs/`. Tree response was not truncated.
- Root areas inventoried: `.github/`, `benchmarks/`, `conformance/`, `docs/`, `examples/`, `scripts/`, `sketches/`, `spec/`, `src/`, `tests/`, `tools/`, and `web/`.
- Repository metadata confirms push/admin permissions for the connected account. Remote branch inventory: `main` only. Open PR inventory: zero.

**Workflow inspection**
- Read all 7 workflow files and `.github/dependabot.yml`; inspected triggers, permissions, concurrency, action pinning, checkout credential persistence, secrets exposure, CI matrix, Pages deployment gating, cleanup guards, and reusable workflow pin.
- No workflow change was justified by the evidence in this pass.
- Primary workflow run `52063618298` completed SUCCESS for code/test head `7fefa6bc1d16c57834017ebbda5d6eae631aa76e`: Python 3.10, 3.12, and 3.13 each ran 1,128 unit tests successfully (5 optional SciPy/NumPy reference checks skipped); interpreter and Python backend each passed 140/140 conformance cases; WASM passed 97/140 supported cases, with 43 explicitly unsupported cases skipped and 0 failures. Ubuntu x64 and ARM64 f64 oracle jobs succeeded; Pages deployment and post-CI autopilot dispatch succeeded.
- Current `main` head `2bd546f4a115d847a3cd9336373f6ce190fe7b81` is a documentation checkpoint after that tested code head. The CI workflow ignores Markdown-only changes, so the above result is evidence for the code/test head, not a new test run on the documentation-only head.
- Autopilot dispatch `52065114705` is PENDING with no jobs returned. Older autopilot run `52055336932` remains IN_PROGRESS and its main job's autopilot step is IN_PROGRESS; its log endpoint currently returns 404. No workflow run was cancelled because the active job may still be doing authorized work. This is an unresolved orchestration/queue observation, not a confirmed application-code defect.

**Source inspection scope**
- Inspected symbol inventories and targeted implementation/test sections in `src/nova/archive.py`, `numeric.py`, `core.py`, `wasm.py`, `receipt.py`, `conformance.py`, `units.py`, `obs.py`, `cli.py`, plus `tools/autopilot.py` and relevant tests.
- Rechecked archive path validation and finding evidence binding, WASM batch validation/response handling, capability and child-process isolation, secret allowlisting, and Autopilot change/review gates.
- No new defect was reproduced in this bounded pass. No source or workflow files were changed; no code change is claimed. This is not a whole-repository understanding or security sign-off.

**Next verified work**
1. Recheck the two Autopilot run states and determine whether the pending dispatch advances after the active run reaches a terminal state; inspect logs before any cancellation or workflow change.
2. Continue source-to-caller/test tracing through remaining modules, starting with the execution validator/interpreter and numeric operations; create a focused failing regression before changing code.
3. Keep the test result above scoped to commit `7fefa6b` and rerun the relevant checks for any subsequent source changes.

<div dir="rtl" lang="ar">

**نطاق الفحص:** جرى حصر شجرة المستودع ومراجعة ملفات Actions السبعة وملف Dependabot، مع فحص أجزاء محددة من الأرشفة والحسابات العددية والمفسّر وWASM والإيصالات والمطابقة والوحدات وOBS وCLI وأداة Autopilot واختباراتها.

**التحقق:** نجحت جميع وظائف التشغيل الرئيسية في CI عند commit `7fefa6b`: شغّل كل إصدار Python من 3.10 و3.12 و3.13 عدد 1,128 اختبارًا بنجاح، مع تخطي خمسة اختبارات مرجعية اختيارية تعتمد على SciPy/NumPy. نجح المفسّر وPython backend في 140/140 حالة مطابقة، ونجح WASM في 97 حالة مدعومة مع تخطي 43 حالة غير مدعومة وصفر إخفاقات. نجح اختبار f64 على x64 وARM64 ونشر Pages.

**النتائج غير المحسومة:** تشغيل Autopilot رقم `52065114705` ما زال PENDING بلا وظائف، بينما التشغيل الأقدم `52055336932` ما زال IN_PROGRESS. لم يُلغَ أي تشغيل لأن المهمة النشطة قد تكون ما زالت تنفذ عملاً مصرحًا به. لم يُثبت هذا الفحص وجود عيب جديد قابل لإعادة الإنتاج، ولذلك لم تُجرَ تغييرات على المصدر أو workflows.

**الخطوة التالية:** إعادة فحص حالة التشغيلين وسجلاتهما، ثم متابعة تتبع المفسّر والعمليات العددية عبر المستدعين والاختبارات، وعدم تعديل المصدر قبل إثبات العيب باختبار انحدار مركز.

</div>


## Tensor path bound hardening · 2026-12-27

- Confirmed defect: `extract_numeric_path` eagerly materialized caller-provided path sequences with `list(path)` before enforcing the 1..32 token limit. A malformed/adversarial indexable sequence could therefore trigger unbounded traversal before rejection.
- Fix merged in PR #264: `_validate_path` now checks `len(path)` first, rejects lengths outside 1..32 before indexing, then reads only the bounded index range. It also reports a sequence that changes while being validated as a `NovaError`.
- Regression test: `tests/test_tensor_runtime.py::test_rejects_oversized_path_sequence_before_iteration` supplies a 33-token object whose index accessor raises; the expected path-limit `NovaError` occurs without indexing it.
- Review scope: source and focused tests inspected together; diff contained only `src/nova/tensor.py` and `tests/test_tensor_runtime.py`. Existing list/tuple path handling remains compatible.
- PR #264 was squash-merged after all applicable PR checks succeeded. Merge commit: `60a73a2e20cc4d71db59bfd0be1a84f39b649e01`; merged PR state verified closed/merged.
- CI on PR head `72540e7a3d0919a190b717a7e3ae6ad2de545e67`: Python 3.10, 3.12, and 3.13 each ran 1,129 unit tests successfully (5 optional checks skipped); each interpreter and Python backend passed 140/140 conformance cases; WASM passed 97/140 supported cases, with 43 explicitly unsupported cases skipped and 0 failures; x64 and ARM64 f64 oracle jobs and read-only security/GitGuardian checks succeeded. The post-merge main CI run was queued at checkpoint time and must be checked separately.
- Branch `fix/tensor-path-bounds` was merged; repository maintenance's merged-branch pruning workflow was queued. Do not count a merged branch as an unmerged work item.
- Remaining inspection is not complete: the 488-entry tree is inventoried, but line-by-line/caller/test coverage across every file is still in progress. No claim of full-repository understanding or production security sign-off is made.

<div dir="rtl" lang="ar">

**إصلاح حدود مسارات Tensor:** كان `extract_numeric_path` يحوّل Sequence إلى قائمة قبل فرض حد 32 عنصراً. أصبح يتحقق من الطول أولاً، ثم لا يقرأ إلا الفهارس ضمن الحد. أُضيف اختبار انحدار لمسار عدائي طوله 33 عنصراً يثبت الرفض قبل قراءة أي عنصر.

دُمج الإصلاح عبر PR #264 بعد نجاح الفحوص. Commit الدمج: `60a73a2a20cc4d71db59bfd0be1a84f39b649e01`. نجحت 1,129 وحدة اختبار على كل إصدار من Python 3.10 و3.12 و3.13 (مع تخطي 5 اختبارات اختيارية)، ونجحت مطابقة المفسّر وPython في 140/140، ونجح WASM في 97 حالة مدعومة مع 43 حالة غير مدعومة متخطاة وصفر إخفاقات. نجحت كذلك فحوص f64 على x64 وARM64 وفحوص الأمان.

تشغيل CI على `main` بعد الدمج كان لا يزال في قائمة الانتظار وقت كتابة هذا السجل، ويجب التحقق منه منفصلاً. جرد شجرة المستودع مكتمل، لكن فحص كل ملف وكل مسار استدعاء واختبار لم يكتمل بعد.

</div>


## Oversized numeric validation hardening · 2026-12-27

- Confirmed defect: `experiment._finite` called `math.isfinite(value)` directly on arbitrary in-memory `int`/ `float` values. For integers too large to convert to binary64, Python raises raw `OverflowError`, bypassing NOVA's structured validation error contract. The same leak existed in direct `power_two_proportion` and `mde_two_proportion` validation.
- Fix merged in PR #265:
  - `experiment._finite` now converts inside an `OverflowError` guard, checks the resulting float for finiteness, and raises `NovaError` for unrepresentable values.
  - `numeric._is_finite_input` centralizes the overflow-safe finite predicate and is used by power/MDE probability and alpha validation.
  - Added regression coverage for oversized in-memory experiment alpha and finding p-values, plus oversized control/treatment probabilities, target power, and alpha in direct power/MDE helpers.
- Review scope: four-file diff, two implementation modules and their focused test suites. No dependency or workflow changes.
- PR #265 squash-merged after all applicable checks succeeded. Merge commit: `be1b3fd709ad314fe53cd612a834f7bfe1febdd8`; PR state verified closed/merged.
- CI on PR head `f7307f5ddff6788cb3c2ee142efc1ac187cbff72`: Python 3.10, 3.12, and 3.13 each ran 1,131 tests successfully (5 optional checks skipped); interpreter and Python backend each passed 140/140 conformance cases; WASM passed 97/140 supported cases, with 43 unsupported cases skipped and 0 failures; f64 oracle on x64 and ARM64, GitGuardian, and read-only security audit succeeded.
- Previous merge #264's post-merge main CI was also fully successful: 1,129 tests on each Python version (5 optional skips), 140/140 interpreter and Python conformance, 97/140 WASM supported cases (43 unsupported skipped, 0 failed), both f64 oracles, and Pages deployment succeeded.
- Branch `fix/finite-numeric-validation` is merged; merged-branch pruning workflow is queued. At this checkpoint there are no open PRs. Recheck branch inventory after pruning.
- Remaining inspection is still in progress; inventory does not imply complete line-by-line review of every file or a production security sign-off.

<div dir="rtl" lang="ar">

**إصلاح التحقق العددي:** اكتُشف أن `math.isfinite` قد يرمي `OverflowError` عند تمرير عدد صحيح ضخم إلى التحقق المباشر من التجربة أو Power/MDE، بدلاً من إرجاع `NovaError`.

أُصلح ذلك في PR #265: تحويل عددي محمي من overflow في `experiment.py`، وفحص finiteness آمن في `numeric.py`. أُضيفت اختبارات انحدار لحقول alpha وpValue واحتمالات Power وtarget_power.

دُمج الطلب بنجاح في `be1b3fd709ad314fe53cd612a834f7bfe1febdd8`. نجحت 1,131 وحدة اختبار على Python 3.10 و3.12 و3.13 (مع تخطي خمسة اختبارات اختيارية)، ونجحت مطابقة المفسّر وPython في 140/140، ونجح WASM في 97 حالة مدعومة دون إخفاقات. نجحت فحوص f64 على x64 وARM64 وفحوص الأمان.

</div>

## Autopilot: a new task broke the running ones · مهمة جديدة تعطّل الجارية

**Finding.** In the runs of 2026-12-27 (for example 52055336932) finished attempts ended with `git merge-base HEAD origin/main: fatal: gitfile does not point to a valid repository`. A running task's worktree is owned by its own user with mode 0700; `git worktree prune`, run when another worker started a task, could not see it and deleted its registration. Reproduced with real isolated users and by `test_a_new_worktree_does_not_break_another_tasks_worktree`; both failed before the fix.

**Limits.** No autopilot run has exercised the fix: external-provider execution is manual-only since #272.

<div dir="rtl" lang="ar">

**الخلل.** في تشغيلات 2026-12-27 (مثل 52055336932) انتهت المحاولات بخطأ `gitfile does not point to a valid repository`. مساحة عمل المهمة الجارية ملك مستخدمها بصلاحية 0700، فحين يبدأ عامل آخر مهمة لا يراها `git worktree prune` ويحذف تسجيلها. أُعيد إنتاجه بمستخدمين معزولين حقيقيين وباختبار يفشل قبل الإصلاح.

**الحدود.** لم يجرّب أي تشغيل للطيار الآلي هذا الإصلاح بعد: تشغيل المزوّدين الخارجيين يدوي فقط منذ #272.

</div>

## Autopilot: silent provider failures · فشل صامت للمزوّدين

**Finding.** Run 52108611487 enumerated 18 candidate models: 17 failed the filesystem-edit probe and only one passed, below the required three-model quorum. The 17 failures comprised nine build-only responses, seven upstream server errors, and one model that claimed to create the file but did not. A separate OpenCode 1.19.6 reproduction with a provider returning 429 waited silently until timeout; `--print-logs --log-level ERROR` exposed the provider error.

**Limits.** The original run did not retain provider error details, so rate limiting is not proven as its cause; the observed failures also included upstream server errors and an NVIDIA function/account error.

<div dir="rtl" lang="ar">

**الخلل.** فحص التشغيل 52108611487 ثمانية عشر نموذجًا مرشحًا؛ فشل سبعة عشر في اختبار إنشاء الملف ولم ينجح إلا نموذج واحد، دون النصاب المطلوب وهو ثلاثة. شملت الإخفاقات تسع استجابات لم تتجاوز ترويسة build، وسبعة أخطاء خادم من المزوّدين، ونموذجًا ادّعى إنشاء الملف دون إنشائه. وفي إعادة إنتاج منفصلة على OpenCode 1.19.6 مع مزوّد يرد 429، انتظر التشغيل بصمت حتى انتهاء المهلة؛ وأظهر `--print-logs --log-level ERROR` الخطأ.

**الحدود.** لم يحفظ التشغيل الأصلي تفاصيل أخطاء المزوّد، لذلك لا يمكن إثبات أن حد الحصة كان سببه؛ وشملت الأخطاء المرصودة أيضًا أخطاء خادم وخطأ وظيفة/حساب NVIDIA.

</div>

## Autopilot provider preflight retry — run 52113914486

- The fresh dispatch on main reached provider preflight and then exited before starting any task: only 1 of 18 candidate models passed the filesystem-edit probe, below the configured quorum of 3 (one author plus two independent reviewers).
- Captured failures now distinguish several external causes: upstream server errors from multiple providers, Gemini high-demand response, OpenCode free-usage limits, an NVIDIA function/account binding error, and a model response that claimed to create the probe file but did not satisfy the actual probe.
- This run confirms the provider diagnostics from PR #281 are visible and useful. It does not establish one universal root cause, and no model quorum or independent-review safeguard was weakened.
- No roadmap task was started or merged by this run. Retry only after provider availability/configuration is corrected; do not spin repeated runs against the same failing provider pool.


- 2026-12-30: S1-4 WASM host-memory preflight and transpose integration (implemented and CI-verified, partial): `src/nova/wasm_memory.py` supplies bounded 64-MiB wasm32 sizing, 8-byte pointer/length span checks with a null guard, direct-construction-safe non-overlapping plans capped at 1,024 buffers, and little-endian finite f64[] pack/unpack with exact integer inputs limited to `[-2^53, 2^53]`. `src/nova/wasm.py` and the Node runner use this plan for one row-major f64[] input → core.f64m.transpose → f64[] output. Regression tests cover subnormals, signed zero, rectangular and four-shape batched interpreter parity, typed batch outputs, nonpositive/mismatched dimensions, work limits, aggregate memory limits, and malformed signatures. Exact-head head `9e8116f1d8a7886715e5c79b15b6417e6b6b8a61` passed all test jobs on Python 3.10/3.12/3.13 and both f64 oracle jobs (Actions run `52775715773`); read-only security audit `52775716492` passed. Merged PR #480 produced `403c3317010638f1c2850f054de3d7494fa06517`. Matrix multiplication and all other general array graphs remain unsupported and fail closed; S1-4 is partial, not complete.

## U1-1 canonical serialization / IDs / validation / version compatibility contract pinned

**Finding.** The reference implementation already enforced canonical JSON digesting (`sort_keys`, compact separators, ASCII, non-finite rejection), duplicate-key rejection at load boundaries, closed-schema module/graph/node validation, deterministic DAG validation with effect-ordering and contract checks, and fail-closed format/operation/receipt version handling. These rules were spread across code and spec fragments; U1-1 records them as one verifiable contract in `docs/design/canonical-serialization.md` and pins representative cases in `tests/test_canonical_serialization.py` (including source-map-like unknown fields being rejected by the closed schema).

**Limits.** This is a specification/contract record and test evidence for the current implementation, not a frozen Core v1 guarantee, not a canonical binary format, and not a proof that every future backend preserves the same behavior.

<div dir="rtl" lang="ar">

**الملاحظة.** كان التنفيذ المرجعي يطبق بالفعل بصمة JSON المعيارية (ترتيب المفاتيح، وفواصل مضغوطة، وترميز ASCII، ورفض القيم غير المنتهية)، ويرفض المفاتيح المكررة عند التحميل، ويتحقق من الوحدات والرسوم البيانية والعُقد وفق مخطط مغلق، ويتحقق من DAG حتمي مع ترتيب التأثيرات والعقود، ويرفض تنسيقات وإصدارات العمليات والإيصالات غير المدعومة. كانت هذه القواعد موزعة بين الشيفرة وأجزاء المواصفات؛ لذلك يجمعها U1-1 في عقد قابل للتحقق داخل `docs/design/canonical-serialization.md` ويثبت حالات ممثلة باختبارات `tests/test_canonical_serialization.py`، بما فيها رفض الحقول غير المعروفة الشبيهة بخرائط المصدر وفق المخطط المغلق.

**الحدود.** هذا توثيق ومجموعة اختبارات للعقد الذي يطبقه التنفيذ حاليًا؛ وليس ضمانًا مجمدًا لـCore v1، ولا تنسيقًا ثنائيًا معياريًا، ولا برهانًا على أن كل منفذ مستقبلي سيحافظ على السلوك نفسه.

</div>


## U10-1 graphics abstraction and rendering backend

**Finding.** Added src/nova/graphics.py as a small deterministic graphics library layer: a validated 
ova.graphics.scene/0.1 scene model (canvas, RGBA colors, rect/circle/line draw commands) and a backend interface with three concrete headless backends (svg vector markup, ppm software-rasterized P3 pixels with alpha compositing, 
ull command listing). The same scene renders through each backend via 
ender(...), proving the abstraction is backend-independent. Tests cover validation, round-trip serialization, deterministic output, SVG/PPM pixel-level correctness for representative shapes, alpha blending, and dispatch/error paths.

**Limits.** This is a minimal Stage 10 foundation, not a windowing/GPU/shader/input/asset pipeline. Rasterization is integer-software only (no antialiasing, no text/font rendering, no image textures, no 3D). It is not wired into Core graph ops or the WASM/browser runtime. Larger scenes are bounded by canvas max 4096x4096 and in-memory Python rendering.

<div dir=" rtl\ lang=\ar\>

**الملاحظة.** أُضيف src/nova/graphics.py كطبقة مكتبة رسومية حتمية صغيرة: نموذج مشهد مُتحقق منه 
ova.graphics.scene/0.1 (لوحة، ألوان RGBA، أوامر rect/circle/line) وواجهة خلفية عرض مع ثلاث خلفيات عملية بدون جهاز (svg، وppm بتصيير برمجي نقطي مع دمج alpha، و
ull لقائمة الأوامر). يُعرض المشهد نفسه عبر كل خلفية بـ 
ender(...) مما يثبت استقلال التجريد عن الخلفية. تغطي الاختبارات التحقق، round-trip، الحتمية، صحة SVG/PPM على مستوى البكسل لأشكال ممثلة، دمج alpha، ومسارات الإرسال/الأخطاء.

**الحدود.** هذا أساس Stage 10 أدنى وليس نظام نافذة/GPU/shader/إدخال/أصول. التصيير البرمجي صحيح فقط (بدون antialiasing/نص/خطوط/صور/3D). غير مربوط بعمليات Core graph أو WASM/المتصفح. المشاهد الأكبر مقيدة بحد اللوحة 4096x4096 وبالتصيير في الذاكرة.

</div>


## U2-5 JSON-RPC request identifier validation

The NOVA Text LSP now validates JSON-RPC request identifiers before method dispatch. Request IDs must be strings or integers; null, booleans, floats, arrays, and objects are rejected with `-32600` and a null response ID. Valid string/integer IDs are preserved, and malformed `params` continue to return `-32602`. This prevents invalid structured values from being reflected as response identifiers and keeps malformed requests distinct from notifications. Regression coverage is in `tests/test_language_tooling.py`. This is a narrow protocol-hardening fix, not a claim of full LSP conformance.

## Native AOT compiler timeout argument validation

- Hardened `build_executable` to reject zero, negative, boolean, fractional, string, and null timeout values before graph compilation or subprocess launch.
- Added a focused regression test covering all six invalid forms; the validation test does not require a host C compiler.
- Scope is argument validation only. The native backend remains an experimental host-C bootstrap and is not a sandbox.
- CI evidence is pending for the rebased PR head; do not treat this change as verified until required checks pass.



## Native compiler, linker, and object-input restrictions

- **Discovered:** `compiler_path()` accepted arbitrary executable names/paths; `-Wl,-rpath` and arbitrary `-L` directories could alter runtime library resolution; extra object files were accepted without trust-root, symlink, hard-link, or file-type checks.
- **Implemented (verification pending):** PR #686 allow-lists compiler driver names (`cc`, `gcc`, `clang`), rejects `-rpath` and custom `-L`, and restricts extra objects to single-link regular `.o`/`.obj` files under private process-owned working/output directories that are not group/world-writable; symlink components and paths outside those roots are rejected.
- **Regression coverage:** Non-allow-listed compilers, rpath/custom library paths, symlinks, and out-of-root object paths are rejected.
- **Evidence status:** Exact-head CI is pending; the native backend remains an experimental host compiler integration, not an execution sandbox.

## U3-7 service providers — fixture validation hardening · 2026-12-30

- Added a partial Python API for binding named providers to graph-declared `Trace.Write` and `File.Read` capabilities. It rejects missing, mismatched, and unused providers before execution and returns deterministic provider records plus a digest.
- Added `RecordingTrace` and `FixtureFiles`; fixture reads use the existing scoped `File.Read` grant and temporary directories are cleaned after execution.
- Review found that `FixtureFiles` measured every supplied value with `len(value)` before checking its type. A non-sized invalid value (for example an integer) therefore raised raw `TypeError` instead of the documented structured `NovaError`. Validation now checks the mapping, path, and bytes type before accumulating the bounded total; NUL-containing paths are rejected.
- Added regression coverage for a non-bytes value and a NUL-containing path. The original provider slice passed all required checks in PR #449 run [52707715580](https://github.com/md1god/NOVA/actions/runs/52707715580): Python 3.10/3.12/3.13 and f64 x64/ARM64 succeeded. The follow-up canonical-path hardening below is separate and remains pending CI.
- Remaining U3-7 scope: provider evidence in signed receipts, NOVA Text `needs/provide` syntax, and additional providers only when corresponding operations exist. This is not a sandbox.


## U3-7 fixture path identity hardening · 2026-12-30

- **Finding:** `FixtureFiles` previously accepted noncanonical spellings such as `a/` and `a//b`. Distinct mapping keys could resolve to the same filesystem target; write order could change the served bytes while the sorted provider configuration digest remained unchanged. A file path could also conflict with another fixture path that used it as a parent directory.
- **Fix:** fixture paths must now be canonical relative POSIX paths. Absolute paths, backslashes, drive/stream colons, empty/dot/dot-dot components, trailing/double separators, and non-UTF-8 strings are rejected. File/parent prefix collisions are rejected before any temporary directory is created; fixture writes are sorted and use validated path components.
- **Regression coverage:** alias spellings, Windows-style paths, and file/parent collisions must fail with structured `NovaError(INVALID_INPUT)`.
- **Verification:** implementation and regression are present on the follow-up branch; CI is pending. Do not count this follow-up as verified until the current PR head passes the Python matrix and required audits.


## File.Read scope ancestors and hard-link policy

- **Discovered:** `_scope_root` rejected only a symlink at the final scope component; `resolve()` silently followed symlinked ancestors. The descriptor-open path did not reject hard-linked regular files.
- **Implemented (verification pending):** PR #687 traverses the original scope path using `dir_fd` plus `O_NOFOLLOW` before resolving it, and rejects targets whose `st_nlink` is not exactly one.
- **Regression coverage:** Symlinked scope ancestors and hard-linked targets are rejected.
- **Evidence status:** Exact-head CI is pending. The file reader still fails closed when secure descriptor-relative open primitives are unavailable.

## Repository branch hygiene guard — 2026-12-30

| Repository branch hygiene (implemented, CI pending): the merged-branch workflow also prunes stale task branches only when their tree exactly matches the default branch or their commit tip is already contained in it; it rechecks open PR usage, branch SHA and protection immediately before deletion. Branches with unique changes are preserved; `feat/nova-orchestrator-2026-12-25` is explicitly excluded. | `.github/workflows/prune-merged-branches.yml`, `tests/test_branch_prune_workflow.py` |

## U12-1 — Separate execution receipts from proof artifacts · 2026-12-30

- **Implemented, partial:** added `src/nova/proof_artifact.py` as a separate envelope validator for the design-only `nova.proof-artifact/0.1` schema. It validates exact fields, claim/assumption kinds, operation references, canonical base64 and SHA-256 payload digests.
- **Boundaries:** `proof_artifact_report` reports envelope/payload integrity only and always sets `formal_status: incomplete` with `checker: null`. It does not type-check propositions, parse proof terms, or establish theorem validity. A digest is not authentication.
- **Receipt separation:** existing `nova.receipt/0.1–0.3` formats and replay semantics remain unchanged; tests confirm receipts contain no proof fields and remain replayable independently.
- **Resource limits:** 16 MiB envelope, depth 32, 100,000 JSON nodes, 8 MiB per decoded payload and 1,024 assumptions. JSON size is preflighted before serialization.
- **Verification:** regression tests are in `tests/test_proof_artifact.py`; CI is pending on the PR head.

## U11-1 scientific numerics and deterministic FIR · 2026-12-30

- **Implemented, partial:** added `src/nova/signal.py` with bounded FIR convolution and moving average. Boundary modes are explicit (`full`, `same`, `valid`); same-mode even-kernel centering is fixed at `floor((m-1)/2)`. Inputs are rounded to f64 first, accumulated as exact binary rationals and rounded once per output. Overflow and non-zero underflow fail closed.
- **Limits:** 100,000 samples, 65,536 coefficients, 2,000,000 sample-coefficient work units, and 165,536 output samples. This is a library helper, not a Core graph operation.
- **Not done:** FFT/IFFT, complex spectra, IIR filters, audio decode/spectral analysis, GPU kernels, Core dispatch, correlated uncertainty and automatic unit propagation through tensors. U11-1 remains partial.
- **Verification:** original PR head passed Python 3.10/3.12/3.13 and f64 oracle x64/ARM64 in [run 52727863306](https://github.com/md1god/NOVA/actions/runs/52727863306); rebased branch requires its own full CI before merge.

## S3-1 text token and n-gram frequency · 2026-12-30

- **Implemented, partial:** added `core.text.token.frequency` and `core.text.ngram.frequency` with typed Core signatures and handlers in the reference interpreter and compiled-Python backend.
- **Determinism contract:** `whitespace_1` uses an explicit pinned whitespace table (Unicode White_Space plus U+001C–U+001F ASCII separators); punctuation remains part of tokens. Counts and n-gram windows are sorted by Unicode code-point order. Normalization is explicit: `none` or versioned `arabic_1`; no implicit case folding.
- **Output and bounds:** canonical `nova.text-frequency/0.1` JSON string; original/normalized UTF-8 text 16 MiB, tokens 1,000,000, serialized result 64 MiB, n-gram work 20,000,000 window-token visits. Oversized inputs/results/work fail closed.
- **Backend boundary:** validator, reference interpreter and compiled-Python support are declared. Browser, WASM and Native C11 must reject/report unsupported. No cross-backend equivalence is claimed.
- **Not done:** no typed map/list Core result, FFT/IFFT, FIR/IIR filters, spectral/window functions, audio decoding or audio-frequency statistics. S3-1 remains partial.
- **Verification:** original PR head passed Python 3.10/3.12/3.13 and x64/ARM64 f64 oracle jobs in [run 52722536236](https://github.com/md1god/NOVA/actions/runs/52722536236). This rebased head requires fresh exact-head CI before merge.

## U12-2 — bounded propositional proof kernel · 2026-12-30

- **Implemented, partial:** added `src/nova/proof_checker.py` with a small closed proof-term kernel for atoms, falsity, conjunction, disjunction and implication. Supported rules are assumption, implication introduction/elimination, conjunction introduction/elimination, disjunction introduction/elimination and falsity elimination.
- **Checked claim boundary:** the kernel checks that a bounded derivation yields the artifact proposition from its explicit assumptions. It does not establish that the subject NOVA graph, interpreter, compiled backend, WASM output or native code implements that proposition; external assumptions remain assumptions.
- **Resource limits:** each decoded payload <=1,000,000 bytes; formula <=4,096 nodes/depth 64; proof <=10,000 nodes/depth 64; assumptions <=1,024. Duplicate JSON fields, noncanonical payloads, unknown rules and mismatched conclusions fail closed.
- **Report:** `nova.proof-artifact-report/0.2` includes checker identity and `proof_check.status` (`checked`, `rejected`, `unsupported`). `formal_status` remains `incomplete` even after a derivation check.
- **Not implemented:** arithmetic/quantifier reasoning, induction, SMT, refinement proofs, memory-safety or termination proofs, compiler refinement, target correspondence, signatures, proof provenance and proof-carrying code. The kernel implementation/runtime is not independently verified and remains in the trusted computing base.
- **Verification:** regression tests cover the supported rules, scoping, mismatches, unsupported terms, canonical JSON and resource bounds. Exact-head CI and security-audit results are pending; do not count this slice as verified or complete until they pass.


## S1-4 WASM transpose ABI · 2026-12-30

- **Implemented, partial, and verified:** added a bounded row-major `f64[]` transpose path to the experimental WASM backend using the checked wasm32 linear-memory planner and Node input/output marshalling. The supported ABI slice is deliberately narrow: one `f64[]` input, one transpose node, and one `f64[]` output. PR #480 merged this slice; exact-head test matrix `52775715773` and read-only security audit `52775716492` passed.
- **Defects found during review and fixed before rebasing:** the loop-exit branch now targets the enclosing block (`br 2`), and WASM binary section literals emit actual bytes rather than double-escaped backslash text.
- **Regression tests:** rectangular 2×3 reference-interpreter parity, output length, shape mismatch, work-limit rejection, and continued rejection of matrix multiplication.
- **Status:** merged in PR #480 (`403c3317010638f1c2850f054de3d7494fa06517`). Exact-head test matrix (`52775715773`) and read-only security audit (`52775716492`) passed. S1-4 remains partial until matrix multiplication has its own documented ABI and exact interpreter-equivalent accumulation, broader cross-backend tests pass, and the remaining general array gaps are addressed.

- **Decoder defect found and fixed in review:** `_decode_wasm_output` previously rejected every non-string value before checking the declared `f64[]` type, although the Node runner correctly returns a typed object for arrays. Type-directed array decoding now runs before scalar string validation, with direct tests for valid payloads and inconsistent lengths. The corrected exact head passed CI run `52775715773` and was merged in PR #480.

- **Two more end-to-end defects found and fixed:** the WASM version bytes in the module header were still double-escaped after correcting the magic prefix, and batch response validation accepted only scalar strings even though array outputs are typed objects. The full eight-byte magic/version header is now emitted correctly, and batch validation dispatches by declared output type. Regression tests now assert the binary header and exercise a mocked typed `f64[]` batch response through `run_batch`.

- **Dimension edge coverage:** added WASM runtime regression checks for zero rows and negative columns in addition to shape mismatch and the configured matrix-work ceiling. These reject before any transpose element access.

- **Aggregate resource bound added:** each array-enabled WASM batch job reserves its validated linear-memory plan, so the batch now sums those reservations and rejects a total above 64 MiB before Node starts. This closes the amplification gap where many individually bounded array modules could otherwise multiply memory use. A regression test confirms rejection occurs before Node lookup/execution.

- **Binary64 preservation coverage:** added an end-to-end transpose case containing negative zero, the minimum positive subnormal, a large negative finite value, and the maximum finite binary64 value. The test compares packed output bytes with the reference interpreter, not only numeric equality.

- **Malformed batch signature hardening:** batch signature validation now runs before any typed-array unpacking or memory-plan access. A malformed one-field signature previously could raise an incidental Python `ValueError`; it now fails closed with the documented `NovaError` diagnostic before Node is started. Added a regression test proving that behavior.

- **Batch differential coverage expanded and verified:** one Node batch checks four deterministic rectangular shapes (1×1, 2×3, 3×2, 4×5) against the reference interpreter, comparing packed binary64 bytes for each result. This exercises repeated instances and aggregate batch-memory accounting; exact-head CI run `52775715773` passed and PR #480 merged.


## S1-4 WASM CI correction · 2026-12-30

- **CI failure evidence:** exact-head run `52772632074` (Python 3.13) reported 7 unit-test failures. Five were the same postcondition regression: the rebased WASM emitter mislabeled graph `ensures` failures as precondition failures, changing the established message/result and the frozen conformance baseline. One was a test asserting a double-escaped string instead of the 8 actual WASM header bytes. One documentation test still required the literal phrase `WASM remains unsupported` after the support boundary was refined.
- **Fixed on the current branch:** WASM graph `ensures` now emit `POSTCONDITION_FAILED` / execution category and the established postcondition message; the header test compares the actual binary magic/version bytes; the matrix specification explicitly states that full S1-4 support remains incomplete because only transpose is supported and matmul remains unsupported.
- **Verification status:** the corrected exact head `9e8116f1d8a7886715e5c79b15b6417e6b6b8a61` passed Actions run `52775715773` on Python 3.10/3.12/3.13 and read-only security audit `52775716492`; PR #480 merged as `403c3317010638f1c2850f054de3d7494fa06517`. S1-4 is still partial and is not marked complete.

- **Python boundary parity fix:** exact-head CI run `52774651701` found that WASM decoded `f64[]` outputs as tuples while the reference interpreter exports lists. The host boundary now returns a list to preserve the NOVA result shape; the corrected implementation passed exact-head CI run `52775715773` and merged in PR #480.


## Merged-branch cleanup race · 2026-12-30

- **Observed:** after PR #480 merged, `Delete merged PR branch` returned GitHub HTTP 422 `Reference does not exist` because the concurrent prune workflow had already removed the same ref. The branch was verified absent and the prune workflow completed successfully; the failure was an idempotency defect, not a leftover branch.
- **Fix:** deletion now handles only that exact missing-reference response as successful concurrent cleanup. It still fails on permission, authentication, and all other API errors. `tests/test_delete_merged_branch_workflow.py` covers both successful deletion and the race.


- **CI test-harness failure found and fixed:** PR #481 run `52778722030` failed on Python 3.12 and 3.13 because `run_helper()` returned a path inside `TemporaryDirectory`; the directory was removed before the success test read the fake `gh` argument log. The helper now reads and returns the captured arguments while the temporary directory is still alive, and the `main` refusal test checks for a `None` capture. This was a test-fixture lifetime bug; branch deletion behavior itself was not implicated. Corrected PR #481 head `5d01023b03dc62395dc2f21d6abc863eee0d83e7` passed Python 3.10/3.12/3.13 and both f64 oracle jobs in run `52780713036`; read-only security audit `52780713680` passed. PR #481 merged as `95c270cfebf8ccdac53ccf18d59e51940d7df991`.


## Autopilot provider preflight budget · 2026-12-30

- **Failure mode in the previous control flow:** transient model-provider failures could be retried repeatedly until the 300-minute run deadline. Since the readiness gate requires one author plus two independent reviewers, the run could spend a large part of its budget probing unavailable providers before dispatching any roadmap task.
- **Change:** each model probe now has a 120-second timeout and the readiness gate allows at most two rounds (initial probe plus one transient-failure retry). Permanent configuration/model errors are still dropped immediately. If fewer than three usable models remain, the run reports the shortage and exits; the hourly schedule is responsible for retrying later.
- **Regression test and verification:** a permanently rate-limited fake provider is called exactly twice with the 120-second timeout, with one wait between rounds. Exact-head CI [52784066350](https://github.com/md1god/NOVA/actions/runs/52784066350) passed; PR #482 merged as `e8b7bdd3f83c958c4282a007c8f5ac5ee0555dd6`. The subsequent full-main run [52785816467](https://github.com/md1god/NOVA/actions/runs/52785816467) also passed. Autopilot run #52 was then launched with the 128-ID manifest and remained in progress at the latest check; this does not claim that the roadmap tasks have completed.

## Autopilot run #52 — provider quorum unavailable · 2026-12-30

- **Run:** [52785816377](https://github.com/md1god/NOVA/actions/runs/52785816377), job `163386287020`, started from code head `e8b7bdd3f83c958c4282a007c8f5ac5ee0555dd6` and concluded `failure` at the `Run the autopilot` step.
- **Manifest:** the workflow validated the complete 128-ID batch, including the explicitly requested `S2-1`, `X-3`, `U2-7`, `U3-7`, `S3-1`, and `S3-2`. This was manifest validation only; the task executor did not start a task and produced no task branch or PR.
- **Observed blocker:** model preflight required three usable models (one author plus two independent reviewers), but found `0/3` after its configured two bounded rounds. The logs record Gemini high-demand/quota failures, OpenRouter and Mistral upstream errors, Groq daily token limits, and OpenCode free-tier limits/service errors. The run's configured pool therefore supplied no model capable of passing the filesystem-edit probe.
- **Interpretation:** this is an external provider-capacity/configuration failure, not a NOVA test failure. The bounded preflight behaved as designed and exited rather than spending the full task budget. Do not weaken the independent-review quorum or count any roadmap item as complete from this run.
- **Repository state after documentation PR #483:** `main` is `9e2d7a090b17ef9a16df7ae5ec67a7a348f74d61`; only `main` remained and there were no open PRs. Maintenance/security audit [52790106086](https://github.com/md1god/NOVA/actions/runs/52790106086) passed. Full Python/F64 CI [52785816467](https://github.com/md1god/NOVA/actions/runs/52785816467) passed on the predecessor code head `e8b7bdd3`; PR #483 was Markdown-only and test CI ignores Markdown paths.

## U3-7 — provider metadata preflight · 2026-12-30

- **Finding:** `run_with_providers` previously opened providers and executed the graph before calling `provider_record`. A provider with missing or invalid metadata/configuration could therefore run an effect and only then raise while the system tried to create the provider evidence record.
- **Fix:** provider identity, positive version, callable lifecycle/config methods, and canonicalizable configuration mapping are validated before any provider is opened. The resulting identity/configuration record is snapshotted before execution and reused after provider cleanup. Non-mapping provider collections and invalid provider keys now fail with structured `NovaError(INVALID_INPUT)`.
- **Regression coverage:** `tests/test_service_effects.py` proves missing/non-mapping config is rejected without opening the provider or calling the executor, checks the preflight ordering, and verifies malformed provider collections fail structurally. Additional tests confirm provider-opened capabilities must carry the declared authority, all grants/providers are closed despite a failing close handler, and cleanup failures do not mask an existing execution error.
- **Scope:** U3-7 remains partial. The existing provider receipt format is replayable but unsigned and separate from `nova.receipt`; NOVA Text `needs/provide` syntax and clock/random support outside interpreter/compiled Python remain outstanding.

## U0-5 — generated feature/status manifest · 2026-12-31

- **Change:** `src/nova/catalog.py` now holds the declarative feature descriptions plus `collect_feature_evidence()` / `build_feature_manifest()`. `tools/nova_feature_manifest.py` renders `docs/FEATURE-STATUS.json` from live operation passports (`tools/generate_support_matrix.py`) and `conformance/compatibility-baseline/v0.1-baseline.json`, and supports `--check`, `--path` and `--as-of`.
- **Fail-closed evidence validation:** malformed passport/baseline formats, passport operation-count mismatches, backend supported-count mismatches, non-additive conformance counts, totals differing from the manifest case count, and any recorded failed conformance case are rejected before generation.
- **Regression coverage:** `tests/test_feature_manifest.py` checks generated-vs-checked-in equality, drift detection, live registry counts (`core`, `wasm`, `native_c11`, plus passport backend counts), baseline conformance counts, defensive copies, and rejection paths. Focused suite: 39 tests passed in the Codespace.
- **Boundary:** the manifest records declared registrations, type subsets and finite conformance counts; it is not a semantic-equivalence proof. The prose feature descriptions remain reviewed source data and must be updated when behavior changes.
## U13-1 — structured concurrency foundation · 2026-12-31

- **Change:** added `src/nova/concurrency.py` and `tests/test_concurrency.py` (28 tests). The module provides `Scope` (owned task join, sibling cancellation, root-cause error propagation), `CancellationToken` (cooperative, cascading, typed cancelled error), `Channel` (bounded FIFO, timeouts, close-drain), `Mutex`, `Semaphore`, `AtomicInt` (bounded i64, U3-2 ordering subset), `gather_ordered`, and `run_async`.
- **Invariants tested:** spawning outside an active scope fails closed; duplicate names/task limits fail closed; first task failure cancels siblings and root error wins over sibling cancellation; body exceptions cancel and join; close drains buffered items then fails closed; over-release and non-owner mutex release fail closed; atomic overflow leaves state unchanged; concurrent `fetch_add` from 8 threads totals exactly 4000.
- **Boundary:** Python host library layer only, not Core graph syntax or WASM/browser runtime; cancellation is cooperative and threads are joined, never killed; atomic serialization is not a JIT/native memory-model proof; no scheduler, worker pool, GPU or distributed execution.

## U18-1 — public specifications and ABI summary · 2026-12-31

- **Change:** published `docs/standards/specifications.md` (contract index, maturity labels, versioning rules, evidence separation, package manifest/lockfile contract, gaps) and `docs/standards/abi.md` (C ABI 0.1 scalar slice, `nova.graph/0.1`, portable JSON envelopes, fail-closed unsupported behavior). Added `tests/test_public_spec_coverage.py` and linked both docs from README.
- **Coverage checks:** every `docs/spec/*.md` is indexed; every C ABI header symbol and status value is documented and the status table matches the header; referenced source/spec paths exist; required non-claim boundaries (draft/partial, not a proof checker, no stable native ABI, no package tooling, no agent transport) are explicit.
- **Boundary:** publication only; does not freeze Core v0.1, implement package tooling, add a native Core ABI, or modify `spec/`/`docs/spec/`.
- **Change:** added `src/nova/concurrency.py` and `tests/test_concurrency.py` (28 tests). The module provides `Scope` (owned task join, sibling cancellation, root-cause error propagation), `CancellationToken` (cooperative, cascading, typed cancelled error), `Channel` (bounded FIFO, timeouts, close-drain), `Mutex`, `Semaphore`, `AtomicInt` (bounded i64, U3-2 ordering subset), `gather_ordered`, and `run_async`.
- **Invariants tested:** spawning outside an active scope fails closed; duplicate names/task limits fail closed; first task failure cancels siblings and root error wins over sibling cancellation; body exceptions cancel and join; close drains buffered items then fails closed; over-release and non-owner mutex release fail closed; atomic overflow leaves state unchanged; concurrent `fetch_add` from 8 threads totals exactly 4000.
- **Boundary:** Python host library layer only, not Core graph syntax or WASM/browser runtime; cancellation is cooperative and threads are joined, never killed; atomic serialization is not a JIT/native memory-model proof; no scheduler, worker pool, GPU or distributed execution.

- **Change:** added `src/nova/agent_artifacts.py`, `tools/generate_agent_artifact_schemas.py`, nine `schemas/agent/agent-artifact-<kind>-0.1.schema.json` files, `tests/test_agent_artifacts.py` (14 tests), and `docs/design/agent-artifacts.md`. Kinds: task, source, core, plan, patch, diagnostics, tests, receipt, proof.
- **Validation highlights:** exact envelope/payload field sets; defensive copies; SHA-256 over canonical body; duplicate JSON keys, non-finite numbers, invalid UTF-8, and >1 MiB input rejected; patch added/modified/deleted digest consistency; test counts sum to total and status consistency; proof `formalStatus` restricted to `incomplete`/`candidate`; report always `authenticated: false`, `formalProof: false`.
- **Drift control:** `tools/generate_agent_artifact_schemas.py --check` output `agent artifact schemas are current`; focused suite 14 tests OK.
- **Boundary:** schema/integrity only; no signatures, identity, transport, storage, patch application, or proof checking. Referenced source/Core/receipt/proof content is bound by digest only.

## U14-3 — provider-neutral agent adapters · 2026-12-31

- **Change:** added `src/nova/agents/__init__.py`, `src/nova/agents/providers.py`, `tests/test_agent_providers.py` (16 tests), `docs/design/agent-providers.md`. Built-in adapter names: `claude-code`, `gemini`, `openai-codex`, `local`; formats `nova.provider-request/0.1` and `nova.provider-response/0.1`.
- **Security behavior:** closed config with provider-specific rules; recursive secret-like key rejection without echoing values; endpoint validation rejecting embedded credentials, fragments, whitespace, non-http(s) schemes; credentials only via `api_key_env` resolution in memory or an explicit in-memory argument; Claude Code rejects inline credentials and delegates auth to its CLI.
- **Validation highlights:** all request builders produce deep copies; envelope validated before translation; response parser rejects malformed JSON/UTF-8, non-finite values, tool-call argument errors, and responses over 4 MiB; local provider requires explicit endpoint.
- **Boundary:** pure request/response translation; no network I/O, subprocess calls, streaming, retries, or live provider conformance. Custom adapters can be registered without modifying built-ins; built-ins cannot be unregistered.

## U14-4 — agent roles, scoped permissions, branch isolation, auditable handoffs · 2026-12-31

- **Change:** added `src/nova/agents/__init__.py`, `src/nova/agents/governance.py`, `tests/test_agent_governance.py` (20 tests), `docs/design/agent-governance.md`. Formats: `nova.agent-grant/0.1`, `nova.agent-handoff/0.1`, `nova.agent-handoff-report/0.1`.
- **Roles:** observer (`read`), planner (`read`,`propose`,`handoff`), implementer (+`write`,`test`), reviewer (`read`,`review`,`handoff`), integrator (`read`,`review`,`integrate`,`handoff`). Handoffs: planner→implementer; implementer→reviewer/planner; reviewer→integrator/implementer; integrator→planner.
- **Security behavior:** grants bind agent+task+`agent/<agent>/<task>` branch; authorize fails closed with `nova.capability.missing` for role/grant action gaps and `nova.capability.authority_mismatch` for branch mismatch, protected branches (`main`/`master`/`release/*`), protected write paths (`spec/`, `docs/spec/`, `.github/`), and out-of-scope/traversal paths. Handoff construction requires receiver read scope on every changed path, sender write scope for implementer senders (read scope for reviewer/integrator senders; planners cannot hand off changed paths), and distinct base/head commits when paths change.
- **Audit chain:** handoff digest is SHA-256 over canonical body; `HandoffLog` validates sequence starting at 1, previous-digest linkage, task continuity, agent/role continuity, branch continuity, and unique ids. Report always states `authenticated: false` and `formal_proof: false`.
- **Boundary:** no authentication/signatures/git enforcement; chain is tamper-evident only relative to an anchored root digest; re-signing the tail is accepted; handoff is not proof work occurred. Existing `nova.agent_protocol` canonical encoder reused.

## U14-5 — independent adversarial review and multi-model disagreement · 2026-12-31

- **Change:** added `src/nova/agent_review.py`, `tests/test_agent_review.py` (11 test methods), `docs/design/agent-review.md`. Formats: `nova.agent-review/0.1`, `nova.agent-review-report/0.1`.
- **Independence:** author and reviewer are closed `{agent, model}` identities; self-review by same agent or same model is rejected with `nova.capability.authority_mismatch`. Panels require unique reviewer agents and unique reviewer models (multi-model disagreement), unique review ids, and matching target digest.
- **Verdict rules:** `approve` forbids `blocker`/`major` findings; `reject` requires a blocking finding; `abstain` forbids blocking findings. Findings have bounded ids, four severities, category tokens, and 1..2048 char messages; canonical records sort findings by id.
- **Decision rules:** `insufficient_reviews` below quorum; `rejected` if any reject at quorum; `approved` only if quorum and every verdict approve; otherwise `needs_resolution` (abstentions/mixed). Report records verdict/severity counts, `unanimous`, `disagreement`, sorted `pairs` agreement, `cross_model`, per-review digests, canonical report digest, `authenticated: false`, `formal_proof: false`.
- **Boundary:** pure deterministic records/aggregation; no model calls or authentication; identifiers are not verified identities; decisions apply workflow rules only.

## U14-6 — agent skills requiring code, tests, and evidence · 2026-12-31

- **Change:** added `src/nova/agents/skills.py`, `tests/test_agent_skills.py` (12 test methods), `docs/design/agent-skills.md`. Formats: `nova.agent-skill/0.1`, `nova.agent-evidence-packet/0.1`, `nova.agent-evidence-report/0.1`.
- **Skills:** closed manifests with bounded name/semver/description, sorted unique `requiredKinds` (must include `tests` and a code kind among `core`/`patch`/`source`), sorted unique `evidenceKinds` (`proof`/`receipt`), `minTestsPassed` in 1..1000000, and 1..16 bounded instructions. Built-ins: `close-task` (patch+tests+proof/receipt), `fix-bug` (patch+tests+receipt), `add-feature` (core+source+tests+proof/receipt).
- **Packets:** bind skill name/version/digest, task id, 1..64 validated artifacts with unique sorted `(kind, artifactId)`, bounded summary, and canonical SHA-256 digest; validation revalidates each artifact and rejects tampering.
- **Gate:** `check_evidence_packet` raises `nova.execution.precondition_failed` with a `violations` list for skill name/version or digest mismatch (modified instructions invalidate packets), missing required/evidence kinds, non-passed tests artifacts, failed tests, or insufficient passed tests; success returns a canonical evidence report with counts, `authenticated: false`, `formalProof: false`.
- **Boundary:** embedded artifacts are validated; externally referenced receipt/proof/log content is not re-verified. Digests are integrity, not authentication/authorship; the gate is a workflow check, not proof of correctness or a checked proof.

## U18-4 — versioning, deprecation, compatibility, RFC, and security response processes · 2026-12-31

- **Change:** added `docs/standards/governance.md`, `docs/standards/security-response.md`, `tests/test_governance_processes.py` (9 test methods).
- **Versioning:** `nova.<family>/<major>.<minor>`; patch editorial only; minor only optional/additive where the contract explicitly allows open extension/negotiation (closed records need a new major/family); major for breaking changes; unknown identifiers/operations rejected or `unsupported`; digests are integrity only. Maturity: `draft` → `candidate` → `stable` → `deprecated` → `retired` with required evidence.
- **Deprecation:** replacement/migration/removal recorded in `docs/standards/specifications.md`; minimum 90 days and two minor releases (or one major release, longer wins); shortened only with published advisory and maintainer approval; removal only in a new major or retirement with fail-closed tests.
- **RFC:** `docs/rfcs/RFC-NNNN-short-name.md` (historic `docs/RFC-CONTROL-FLOW-001.md` grandfathered); states proposed/accepted/implemented/rejected/withdrawn/superseded; required sections Summary, Motivation, Specification, Compatibility, Security and privacy, Alternatives considered, Conformance and test plan, Unresolved questions; maintainer consensus with no unresolved blocking objection.
- **Security response:** GitHub private vulnerability reporting (no invented email), severity table targets (Critical 1/3/7; High 3/10/30; Medium 3/10/90 business/calendar days; Low 5/15/next release), coordinated disclosure default 90 days, GitHub Security Advisory, post-incident review; no bug bounty/payment; secret redaction/rotation rules; supply-chain and safe-harbor rules.
- **Boundary:** process documents, not legal/commercial guarantees or a bug bounty; tests pin required policy text and exact severity targets.

## U14-7 — agent benchmark harness vs source-code baselines · 2026-12-31

- **Change:** added `benchmarks/agent-benchmarks/agent_benchmarks.py`, `run_benchmark.py`, synthetic fixtures, `benchmarks/agent-benchmarks/README.md`, `tests/test_agent_benchmarks.py` (11 test methods). Formats: `nova.agent-benchmark/0.1`, `nova.agent-benchmark-trial/0.1`, `nova.agent-benchmark-report/0.1`.
- **Manifest:** closed fields, bounded identifier/description, sorted unique tasks and models, replicates 1..20, limits 100 tasks × 8 models × 20 replicates × 2 arms = 64000 trials; canonical SHA-256 `manifest_digest`.
- **Trials:** closed record with `nova`/`source` arm, model, replicate, non-negative integer input/output tokens, booleans `valid`/`correct`/`completed` (`correct` implies `valid`; `completed` implies both), `repairAttempts` 0..1000, lowercase SHA-256 `outputDigest`; rejects bool-as-int, malformed ids/digests, extra/missing fields.
- **Evaluation:** requires complete matrix × arms with unique trialIds/cells; missing/duplicate/unknown/out-of-range raise `nova.execution.precondition_failed` with `violations`. Deterministic sorted output independent of input order. Per-arm `tokenCost` (input/output/total/mean), `validity`/`correctness`/`completion` counts+rates, `repair` rate/attempts/success rate; paired `baselineComparison` deltas, `tokenSavingsFraction` `(source-nova)/source`, paired better/worse/equal and lower/higher counts; `perTask` rows. Report digest, limitations, `authenticated: false`, `formal_proof: false`; `validate_report` checks digest/manifest binding.
- **CLI:** real subprocess tests cover stdout/`--out`, incomplete matrix exit 2 with violations, duplicate JSON keys, NaN rejection, broken/missing files.
- **Boundary:** no live model results claimed; only a labelled synthetic fixture exists. Recorded outcomes/tokens are self-reported; correctness depends on preregistered tests; fairness is a protocol obligation.

## U13-2 — Dependency-aware scheduler and effect-aware ordering · 2026-12-31

- **Change:** added `src/nova/scheduler.py` and `tests/test_scheduler.py` (14 tests). Change note: `docs/changes/U13-2.md`.
- **Dependency-aware order:** `build_dependency_graph` extracts producer/output dependencies and unknown refs; `topological_order` uses deterministic Kahn ordering (smallest node id) with optional required-root dependency-closure urgency (preconditions before unrelated nodes). Cycles/unknown refs/bad shapes fail closed.
- **Parallel waves:** `parallel_waves` groups the topo order by deepest dependency depth into deterministic dependency-safe waves (independent nodes may share a wave).
- **Effect-aware ordering:** `check_effect_ordering` detects same-effect conflicts not ordered by an explicit dependency-chain ancestor (same rule as `core.validate_module`); different effect kinds do not conflict. `assert_effect_ordering` fails closed with `nova.validation.invalid_input`.
- **Plan API:** `schedule_graph` / `schedule_module` emit JSON-safe `nova.schedule/0.1` plans (`order`, `waves`, `dependencies`, `dependents`, `urgent`, `effects`, `effect_violations`) and reject module/graph shape errors, duplicates, and effect conflicts.
- **Evidence:** `PYTHONPATH=src python3 -m unittest tests.test_scheduler -v` → Ran 14 tests OK. Includes Core parity check (`core.validate_module` order == scheduler order for a valid traced graph using `core.OP_EFFECTS`).
- **Boundary:** analysis-only layer; no parallel executor, no Core syntax change, no `core.py` refactor (to avoid validation hot-path drift), no memory/data-race proof.

## U18-2 — Public conformance suites and reference vectors · 2026-12-31

- **Change:** added `conformance/public/manifest.json` (`nova.public-conformance/0.1`), `conformance/public/README.md`, and `tests/test_public_conformance.py` (4 tests). Change note: `docs/changes/U18-2.md`.
- **Open terms:** manifest declares `license.spdx=MIT`, points to `LICENSE`, and includes an explicit MIT notice; README states suites/reference vectors are published under repository MIT terms with no separate proprietary license.
- **Suites indexed:** `valid` (53 `.nova` + `.expected.json` reference-vector pairs), `invalid` (93 cases), `property` (1), `compatibility-baseline` (1); total 148 vectors. Manifest counts match actual files.
- **Coverage/stability:** tests assert manifest covers the actual suite files exactly, every referenced path exists/is unique/has no traversal, and `nova.conformance.load_cases(ROOT/conformance)` loads 53 valid + 93 invalid cases matching the manifest.
- **Boundary:** reference-vector package/index only; not a certification program, not a third-party audit, and not a claim that every future NOVA feature has a public vector.

## U13-6 — Determinism and numerical tolerance policy per operation · 2026-12-31

- **Change:** added determinism/tolerance policy metadata to `src/nova/numeric.py` (`POLICY_FORMAT= nova.determinism-policy/0.1`, `operation_policy()`, `determinism_policy()`), plus `docs/determinism-policy.md` and `tests/test_determinism_policy.py` (6 tests). Change note: `docs/changes/U13-6.md`.
- **Coverage:** all 51 `NUM_OPS` have per-op records (`op,family,determinism,number_format,rounding,nan_inf,tolerance,notes`); unknown op fails closed.
- **Rules captured:** IEEE-754 binary64 + roundTiesToEven primitives; no transcendentals for core f64 arithmetic; NaN/Inf rejected (NovaError). `math.fsum` order-independent sums/dot products; exact rational/ scaled fallbacks for mean/variance/std overflow/underflow paths. SplitMix64 (i32 seed mod 2^64), unbiased rejection sampling, Fisher-Yates. Permutation p-value add-one `(1+count)/(B+1)` two-sided with conservative `TIE_RTOL=1e-12`. Exact integer/rational Fisher exact/chi-square. Seeded deterministic bootstrap/simulation/split/confirm.
- **Evidence:** `PYTHONPATH=src python3 -m unittest tests.test_determinism_policy -v` → Ran 6 tests OK. Regression: `tests.test_numeric` → Ran 40 tests OK.
- **Boundary:** policy over `nova.numeric` NUM_OPS/seeded primitives only; not a WASM/native FP claim beyond existing conformance/runtime contracts; not a statistical accuracy/power guarantee.

## Restricted SMT expressions and exact DOM import allow-list · مجموعة SMT محدودة وقائمة استيراد DOM دقيقة

- **SMT expression boundary:** `src/nova/smt.py` restricts the formula language to its declared scalar i32/boolean expression operators and caps variables/time (`MAX_SMT_VARS = 32`, solver timeout 5,000 ms). Division/modulo definedness requires a non-zero divisor; `overflow_div` rejects a statically zero divisor and records the non-zero condition for symbolic divisors. An implication passes the definedness conditions of its child expressions to the enclosing check.
- **SMT-LIB output:** contract names/atoms remain validated and the exporter emits actual line breaks. Exact-output regression coverage prevents literal backslash-`n` text from being mistaken for a valid multi-line SMT-LIB script.
- **DOM imports:** `src/nova/web_boundary.py` now requires an exact member of `ALLOWED_DOM_IMPORTS` (module, name, params, results, capability), not merely a capability string and a set of valid WASM value types. Current allow-list: `nova_dom.get_text` (`dom:read`), `nova_dom.set_text` (`dom:write`), and `nova_dom.dispatch_event` (`dom:events`). This is a contract validator, not a browser process sandbox.
- **Regression/verification:** `tests/test_smt.py`, `tests/test_smt_export.py`, and `tests/test_web_boundary.py` cover non-zero divisor propagation, zero-divisor rejection, real SMT-LIB line endings, and invalid import names/signatures/capabilities. Exact-head CI for PR #682 is still required before these changes are marked verified.
## U12-5 — Formal semantics for a stable Core subset · 2026-12-31

- **Change:** added `docs/formal/core-semantics.md` (`nova.core-semantics/0.1`) and `tests/test_formal_semantics.py` (7 tests). Change note: `docs/changes/U12-5.md`.
- **Subset semantics:** closed abstract syntax; i32/bool domains; DAG dependencies + deterministic topological evaluation environment; rules for `core.const/input`, bool `and/or/not/select`, i32 checked add/sub/mul/div/rem (div0/overflow/MIN-`-1` cases), wrapping add/sub/mul, and i32 comparisons.
- **Errors/purity:** fail-closed validation/execution codes (`nova.validation.error`, `nova.execution.overflow`, `nova.execution.divide_by_zero`); pure subset ops reject capability fields.
- **Evidence:** `PYTHONPATH=src python3 -m unittest tests.test_formal_semantics -v` → Ran 7 tests OK (doc markers + executable semantic cases).
- **Boundary:** selected stable subset only; operational spec, not mechanized proof/model checking; no WASM/native UB claim.

## U13-3 — CPU parallel execution and race detection · 2026-12-31

- **Change:** added `src/nova/parallel.py` and `tests/test_parallel_runtime.py` (9 tests). Change note: `docs/changes/U13-3.md`.
- **Parallel execution:** `execute_parallel` runs scheduler waves in order; independent nodes in a wave run concurrently via bounded `ThreadPoolExecutor` (`max_workers` 1..64, default 8). `execute_graph_parallel` schedules then executes. Results keyed by node id; deterministic error selection by wave order.
- **Race detection:** `detect_data_races`/`assert_race_free` fail closed on effect-order violations from scheduler plans, duplicate node ids/output-slot writers, and duplicate node scheduling across waves; runtime duplicate result slot also fails closed.
- **Evidence:** `PYTHONPATH=src python3 -m unittest tests.test_parallel_runtime -v` → Ran 9 tests OK. Parallelism proven with `threading.Barrier` (2 threads in same wave).
- **Boundary:** host-side Python executor; GIL limits pure-Python bytecode CPU scaling (throughput gains when evaluators release GIL/native). Detection is graph-level (effect/schedule/slot), not a proof against races inside opaque native evaluators/shared mutable host state. No Core syntax/WASM change.

## U17-1 hardware workload analysis (2026-12-31)
- Added deterministic static analysis over 28 real NOVA workloads (`benchmarks/hardware-workloads/`).
- Hot ops ranked by workload prevalence then static count; `euler_primes.nova` dominates raw node count and is reported transparently.
- Evidence: `PYTHONPATH=src python3 -m unittest tests.test_hardware_workloads -v` (3 tests) and regenerated `report.json`/`REPORT.md`.
- Limit: static analysis only; no runtime hardware profiling / fabricated wall-clock numbers.


## NOVA Text structs and test-block hardening (2027-01-01)

- **Implemented:** top-level `struct Name { field: type ... }` declarations and `p: Name = Name(...)` constructors lower at parse time to aliases of earlier typed graph values; structs create no Core node or runtime object and do not change Core/receipt formats.
- **Resolution:** aliases are graph-scoped and resolve in ordinary node inputs, inlined function-call arguments, graph outputs, and `require`/`ensure` contracts. Constructor fields must match the declared field set and exact producer types; only supported scalar field types are accepted (arrays, tensors, and unknown type names fail early); duplicate/empty fields, duplicate type/function names, and unterminated struct declarations are rejected.
- **Review hardening:** struct field labels remain ordinary identifiers (including `__struct__`); no internal alias marker reserves a user field. A later graph `input` cannot reuse a struct binding name.
- **Test blocks:** integrated the current `agent/text-test-blocks` hardening: source preflight before collection, module-scope-only blocks, unique test names, and parser-before-collector CLI order.
- **Regression coverage:** `tests/test_text_struct.py` exercises byte-identical lowering versus the equivalent non-struct program, execution, exact typed fields, missing/extra/duplicate/empty fields, alias resolution in inputs/outputs/contracts, graph scoping, type/function-name collisions, unterminated declarations, later-input name collisions, the `__struct__` field name, and struct aliases passed to inlined function calls. Example: `examples/struct_point.nova`.
- **Verification status:** exact PR head `5588962e6c7ecdc03723a0443a44cf11736a1922` passed Python 3.10/3.12/3.13 (2,209 tests per version; 13 optional skips per version), f64 x64/ARM64, GitGuardian, and the read-only PR security audit. WASM conformance was 102/146 with 44 unsupported cases skipped; native conformance was 95/146 with 51 unsupported cases skipped; both reported zero failures. Deploy and the optional full security/quality audit were skipped by workflow configuration. PR #672 was squash-merged as `b6c3853543c630952761c80f78175c6994588242`. U2-2 remains **PARTIAL**; do not infer full task completion from this parser slice.
- **Boundary:** parser-only lowering; no Core operation, runtime struct layout, generic/payload enum, or receipt-format change.

## NOVA autopilot isolated Rust toolchain visibility (2027-01-01)

- **First failure:** scheduled run `53126433010` found no Cargo in the isolated child PATH. PR #674 added the host Cargo/Rustup path, but the path remained inaccessible to the dedicated task UID.
- **Second failure and correction:** PR #675 (`a8308b15210a6c909e2463c7d04b888e6d974073`) staged the Rust executables and toolchains into a readable, read-only shared tree. Its exact-head CI passed Python 3.10/3.12/3.13 (2,213 tests per version; 13 optional skips), configured conformance, reproducibility, examples, receipt checks, f64 x64/ARM64, read-only security audit, and GitGuardian. The merge-triggered Autopilot run [`53174417026`](https://github.com/md1god/NOVA/actions/runs/53174417026) then confirmed Cargo discovery, but preflight failed with 7 failures and 3 errors (2,213 tests; 16 skips). The log identifies the Rustup state-write boundary: `rustc` could not create `/tmp/nova-autopilot/shared-rust/rustup-home/update-hashes` because the shared `RUSTUP_HOME` was read-only.
- **Current corrective implementation:** keep Rust executable shims and installed toolchains in the shared read-only tree, but create a writable `.rustup` home for each isolated task. Copy the non-secret `settings.toml` into that task home, point its `toolchains` symlink at the shared read-only toolchains, and keep `update-hashes`, `downloads`, and `tmp` task-local and writable. Each task also retains a private `HOME` and `CARGO_HOME`; the runner's host home/configuration/registry/credentials are never exposed.
- **Regression coverage in the follow-up:** `test_ci_children_use_a_staged_readonly_rust_toolchain` checks shared binaries/toolchains, private Rustup/Cargo homes, and task-local writable state. `test_staged_rust_toolchain_is_executable_by_an_isolated_uid` now executes the staged Cargo shim as a distinct unprivileged UID, writes an update-hash file, and verifies that the shared toolchain directory remains non-writable.
- **Cost boundary:** model discovery and explicit `AUTOPILOT_MODELS`/`--models` overrides admit only model IDs explicitly marked free; Codex CLI models are admitted only through the existing ChatGPT-plan auth file. Unmarked/metered API IDs and `opencode/big-pickle` are excluded.
- **Diagnostics improvement:** dispatch preflight now runs `unittest -v` and retains the final 16,000 characters of a failed check, so future sandbox failures preserve individual test names and tracebacks instead of truncating them to 4,000 characters.
- **Verification status:** the task-local Rustup-state fix, UID write regression, and expanded diagnostic output are not yet verified by exact-head CI or a fresh end-to-end Autopilot run. Run `53174417026` stopped in preflight before model probes or worker creation; no task branch/PR was started and no provider model quota was spent. The batch still contains all 128 IDs and remains configured for six dependency/path-gated workers and two independent reviewers.


## Autopilot preflight tests under the isolated CI UID (2027-01-01)

- **Observed failure:** merge-triggered run [#53178895506](https://github.com/md1god/NOVA/actions/runs/53178895506) validated all 128 task IDs and Codex authentication, staged the shared Rust toolchain, then stopped before model probes because its read-only `unittest -v` preflight ran as an unprivileged task UID. Two test-environment assumptions failed (not NOVA runtime behavior): `test_ci_isolation_requires_explicit_opt_in` called `stage_shared_rust_toolchain()` and expected the sandbox UID to see the runner's Cargo executable; `test_subprocess_tests_leave_repository_status_unchanged` invoked plain `git status` on a runner-owned linked worktree, which Git rejects as an untrusted directory.
- **Corrective tests:** the isolation opt-in test now mocks only the host toolchain-staging boundary and asserts it is invoked when isolation is explicitly enabled. The repository hygiene helper trusts only its exact worktree path for the single Git status command and disables optional Git index locks/refreshes; it reports stderr on failure and still compares before/after status.
- **Security boundary:** no production runtime or sandbox permissions were widened. The Git safe-directory exception is command-local and scoped to the test's exact worktree; optional index writes remain disabled.
- **Verification status:** this fix is in follow-up PR preparation and requires exact-head CI plus a fresh Autopilot run. Run #53178895506 is a confirmed preflight failure; its created task refs are not proof of completed task work. No roadmap item is claimed complete from those refs alone.
