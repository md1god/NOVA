# NOVA

Nova is a reference-first systems language and compute/runtime specification. The repository currently ships a Python reference interpreter, a deterministic IR/runtime, and the semantic contract that later native backends must match.

## Status

**English.** Current main is f5689cc87218e297e6fcf3f8b275db90886a9751 (2026-12-31). Merged through recent PRs with required CI checks; see docs/ROADMAP-PROGRESS.md for per-task records. Open PR #599 (U15-3 bootstrap integration slice) may be pending CI and is not counted as merged.

Task-record reconciliation (from `tools/autopilot_tasks.json` vs `docs/changes` on `agent/finish-all`): **75 complete / 53 partial / 0 not started / 128 total** (no missing, no no-status-line). See [docs/ROADMAP-PROGRESS.md](docs/ROADMAP-PROGRESS.md). This is record reconciliation from each record's final `STATUS:` line, not proof that every historical complete task was re-run in this pass.

Implemented now (reference + evidence): reference IR/runtime + verifier, deterministic audit/resource tracing, Python/browser/WASM surfaces, partial stdlib/runtime/graphics/game/ffi/tooling slices, and audited release evidence for the shipped scope. Not shipped as complete: full language/compiler parity, full stdlib/platform/graphics/runtime scope, independent bootstrap compilers, hardware/FPGA evidence, and spec-blocked S3-1/S3-2 remainder.

**العربية.** main الحالي هو f5689cc87218e297e6fcf3f8b275db90886a9751 (2026-12-31). تم تحديث العد من سجلات docs/changes؛ PRs المفتوحة غير المدموجة لا تُحسب (مثل #574 إن لم تُدمج).

الموجود الآن (مرجع + أدلة): مرجع IR/Runtime + verifier، تتبع حتمي للموارد/التدقيق، أسطح Python/Browser/WASM، وشرائح partial للـ stdlib/runtime/graphics/ffi/tooling مع أدلة إصدار للنطاق المشحون. غير مكتمل: تكافؤ لغة/مترجم كامل، اكتمال stdlib/المنصات/الرسوميات/الruntime، bootstrap مستقل، أدلة عتاد/FPGA، وباقي S3-1/S3-2 المحجوب بالـ spec.

# NOVA
### Native Objective Virtual Architecture

**English · العربية** — each section is followed by its Arabic version. Results log: [FINDINGS.md](FINDINGS.md)

NOVA is an experimental architecture project exploring a clearer execution contract between programs and computers.

It is not simply another general-purpose language with different syntax. NOVA investigates a typed execution graph whose operations have explicit inputs, outputs, dependencies, effects, and authority requirements. The long-term goal is to make programs easier to inspect, validate, schedule, and lower to different hardware targets.

> **Status: experimental v0.1 prototype.** This repository contains a versioned JSON-graph validator, Python reference interpreter and backend, a limited NOVA Text authoring syntax, scalar `i32`/`i64`/`u64`/`f64`, boolean and limited `str` operations, one-dimensional `f64[]` scientific operations, an experimental bounded scalar loop-fold, a bounded row-major `f64[]` transpose slice in the experimental WASM backend, and a browser receipt verifier for a narrower supported subset. `nova-build` emits WebAssembly for its supported subset; `nova-native` produces host-native executables through a C11 bootstrap backend for a restricted `i32`/`bool` subset. The WASM transpose ABI currently supports one `f64[]` input, one transpose node and one `f64[]` output; matrix multiplication remains unsupported. The native path is not a general-purpose compiler or a final backend architecture decision. These features have executor-specific limits; NOVA is not yet a general-purpose production language, production compiler, secure sandbox, native processor, formal proof system, or demonstrated performance improvement.
> **الحالة: نموذج أولي تجريبي v0.1.** يضم المستودع مدققًا لرسوم JSON البيانية ذات الإصدارات، ومفسّرًا مرجعيًا ومنفذًا بلغة Python، وصياغة محدودة للغة NOVA Text، وعمليات عددية محدودة للأنواع `i32` و`i64` و`u64` و`f64` والمنطقية والنصوص، وعمليات علمية على مصفوفات أحادية البعد من `f64[]`، وحلقة عددية محدودة تجريبيًا، وشريحة نقل محدودة لمصفوفات `f64[]` في منفذ WASM، ومتحققًا لإيصالات المتصفح ضمن نطاق أضيق. تُنتج `nova-build` ملفات WebAssembly للجزء المدعوم، بينما تُنتج `nova-native` ملفات تنفيذية أصلية عبر مسار تمهيدي بلغة C11 يقتصر على `i32` و`bool`. يدعم مسار نقل المصفوفات في WASM حاليًا مدخلًا واحدًا من `f64[]` وعقدة نقل ومخرجًا واحدًا من `f64[]`؛ أما ضرب المصفوفات فما زال غير مدعوم. لا تجعل هذه الحدود NOVA لغة إنتاج عامة أو مترجمًا إنتاجيًا أو بيئة عزل آمنة أو معالجًا أصليًا أو نظام إثبات رسمي، ولا تثبت تحسنًا في الأداء.

## What works today / what does not · ما يعمل اليوم وما لا يعمل

**English (record reconciliation, 2027-01-01 finish-all pass).** The record count is **75 complete / 53 partial / 0 not started out of 128 tasks** in [docs/ROADMAP-PROGRESS.md](docs/ROADMAP-PROGRESS.md), regenerated from the exact final STATUS line of each task record. Prior audit (PR #661) reverted 5 overclaimed complete records to partial; U4-5/U5-4 were later completed (#663/#664) and U6-2/U6-4/U11-4 were completed (#667). This finish-all pass handled the remaining 54 tasks one-by-one (one commit each) with real code/tests where feasible and honest partial records where blocked by spec-contract remainder, independent implementation/bootstrap equivalence, hardware/mobile toolchain, external review/deployment, or other unavailable evidence. What works today remains the experimental v0.1 subset plus the tested slices added in records: typed JSON-graph validator/interpreter/compiled Python backend, limited NOVA Text lowering, scalar/bounded control flow, experimental WASM subset + browser verifier, restricted C11 native bootstrap, local project/package workflows, conformance/property/differential suites, and tested tool/library slices (SBOM/provenance, native compare, scientific oracles, inspector/ledger, bindings/contracts, web templates, distributed local workers, devtools, etc.) within recorded limits. What does not work / is not claimed: production-ready language/compiler, full stdlib/platform/graphics/runtime scope, full LLVM/MLIR/Cranelift backends, full mobile/OS/hardware/FPGA delivery, independent bootstrap equivalence, two independent implementations, or external independent security/architecture review. NOVA does not replace Python or Rust.

**العربية (مطابقة السجلات، تمريرة finish-all 2027-01-01).** عدد السجلات هو **75 مكتملاً / 53 جزئياً / 0 غير مبتدأ من أصل 128 مهمة** في [docs/ROADMAP-PROGRESS.md](docs/ROADMAP-PROGRESS.md)، ويُعاد توليده من سطر `STATUS` الأخير الدقيق لكل سجل. التدقيق السابق (PR #661) أعاد 5 سجلات مُبالغًا فيها إلى جزئي؛ ثم اكتملت U4-5/U5-4 (#663/#664) وU6-2/U6-4/U11-4 (#667). عالجت تمريرة finish-all المهام الـ54 المتبقية واحدةً تلو الأخرى (commit لكل مهمة) مع كود/اختبارات حقيقية حيث أمكن، وسجلات جزئية صادقة حيث وُجد عائق spec-contract أو تكافؤ تنفيذ مستقل/bootstrap أو عتاد/سلسلة أدوات هاتف أو مراجعة/نشر خارجي أو دليل غير متاح. ما يعمل اليوم يبقى نطاق v0.1 التجريبي مع الشرائح المختبرة المضافة ضمن حدودها المسجلة. ما لا يعمل/لا يُدّعى: لغة/مترجم إنتاجي كامل، اكتمال stdlib/المنصات/الرسوميات/الruntime، خلفيات LLVM/MLIR/Cranelift كاملة، تسليم هاتف/نظام تشغيل/عتاد/FPGA كامل، تكافؤ bootstrap مستقل، تنفيذان مستقلان، أو مراجعة أمنية/معمارية خارجية مستقلة. NOVA لا تحل محل Python أو Rust.


### Platform capability boundary hardening

PR #684 pins scoped SQLite targets with descriptor-relative no-follow traversal, rejects symlink/hard-link and SQLite sidecar hazards, rechecks each operation's authority, bounds platform JSON inputs, and closes loopback network resources in `finally` paths. Receipt replay has an in-memory effect simulator to avoid opening host services. Exact-head CI is pending; descriptor-backed SQLite fails closed on hosts without `/proc/self/fd` or `/dev/fd` support.

## Verified status snapshot · ملخص الحالة المثبتة (2026-12-31)

**English.** Current `main` is `5ff48aaa949fcb3a73abe2b70c705247f1e81a88` (2026-12-31). Merged since prior snapshot include PRs #506/#515/#517/#519/#520/#524/#525/#529/#526/#527/#528/#530/#531/#532/#534/#535/#536/#538/#539/#540/#541/#542 (merged after required CI checks). Stale/conflicting PRs (#486/#509/#513/#516/#521/#522) were closed with evidence; obsolete branches deleted.

Task-record reconciliation (from `tools/autopilot_tasks.json` vs `docs/changes`): **75 complete / 53 partial / 0 not started / 128 total** (no missing, no no-status-line). See [docs/ROADMAP-PROGRESS.md](docs/ROADMAP-PROGRESS.md). This is record reconciliation, not proof that every historical complete task was re-run in this pass.

Autopilot/Codex: manual dispatch created run [52931728000](https://github.com/md1god/NOVA/actions/runs/52931728000) (pending/queued by concurrency) behind in-progress run [52924862475](https://github.com/md1god/NOVA/actions/runs/52924862475). Run 52924862475 shows `Validate Codex CLI subscription auth` **success** in Actions, but remained in `Run the autopilot` with no observed log/update during this pass; no end-to-end proof that all three configured models completed real task work. GitHub Actions variables confirm `CODEX_AUTOPILOT_MODELS=gpt-6.3-astra,gpt-6.2-sol,gpt-6.1-terra` and `NOVA_AUTOPILOT_ENABLED=true`; `CODEX_AUTH_JSON` secret exists by name (value not inspected). Local Codex CLI evidence (no secrets printed): `codex-cli 0.180.0`, logged in via ChatGPT, `codex exec` returned `OK`.

**العربية.** `main` الحالي هو `5ff48aaa949fcb3a73abe2b70c705247f1e81a88` (2026-12-31). دُمجت PRs متعددة بعد الفحوصات الخضراء (منها #506/#515/#517/#519/#520/#524/#525/#529/#526/#527/#528/#530/#531/#532/#534/#535/#536/#538/#539/#540/#541/#542). أُغلقت PRs مكررة/قديمة مع دليل وحُذفت فروعها.

مطابقة سجلات المهام (من `tools/autopilot_tasks.json` مقابل `docs/changes`/`docs/proposals` على `main`): **44/128 مكتملة، 6 جزئية، 1 بدون سطر STATUS (U11-1 ومحتواها يشير إلى partial)، 77 مفقودة**. الجدول التفصيلي في [docs/ROADMAP-PROGRESS.md](docs/ROADMAP-PROGRESS.md). هذه مطابقة سجلات وليست إثباتًا بإعادة تشغيل كل مهمة مكتملة تاريخيًا.

Autopilot/Codex: أُنشئ تشغيل يدوي [52931728000](https://github.com/md1god/NOVA/actions/runs/52931728000) وهو pending/queued بسبب concurrency خلف التشغيل [52924862475](https://github.com/md1god/NOVA/actions/runs/52924862475) الذي أظهر نجاح خطوة `Validate Codex CLI subscription auth` داخل Actions لكنه بقي في خطوة `Run the autopilot` دون تحديث/سجل جديد ملحوظ خلال هذه المراجعة؛ لذلك لا يوجد إثبات طرف-إلى-طرف أن النماذج الثلاثة المضبوطة أنجزت مهام فعلية. متغيرات Actions تؤكد `CODEX_AUTOPILOT_MODELS=gpt-6.3-astra,gpt-6.2-sol,gpt-6.1-terra` و`NOVA_AUTOPILOT_ENABLED=true` ووجود secret باسم `CODEX_AUTH_JSON` (بدون فحص قيمته). دليل Codex المحلي (بدون طباعة أسرار): `codex-cli 0.180.0`، تسجيل دخول ChatGPT، و`codex exec` أعاد `OK`.

- 2026-12-29: Native AOT bootstrap and shared conformance adapter (partial, verified): `nova-native` lowers only the scalar `i32`/`bool` subset through the C11 bootstrap backend; `nova-conformance --backend native` exercises the shared 146-case corpus. PRs [#413](https://github.com/md1god/NOVA/pull/413) and [#414](https://github.com/md1god/NOVA/pull/414) merged. CI run [52561970159](https://github.com/md1god/NOVA/actions/runs/52561970159) passed on Python 3.10/3.12/3.13: Native 95/146 supported fixtures passed, 51 explicitly unsupported fixtures skipped, zero failures; Interpreter and Python each 146/146; WASM 102/146 with 44 unsupported skips; 1,441 unit tests per Python version (five optional skips); x64 and ARM64 f64 oracle jobs passed. This does not imply native f64, arrays, strings, control flow, effects, stable ABI/FFI, cross-compilation, debug info, or sandbox support. Native runtime errors are not yet the full stable C6 cross-backend payload. C11 remains a bootstrap target, not a permanent IR choice; LLVM/MLIR/Cranelift remain undecided. · مسار AOT الأصلي ومحوّل المطابقة المشتركة (جزئي ومتحقق): يقتصر `nova-native` على `i32`/`bool` عبر C11؛ واجتاز CI للمحوّل 95/146 حالة مدعومة، وتخطّى 51 حالة خارج النطاق صراحةً، دون إخفاقات، مع نجاح الاختبارات على إصدارات Python الثلاثة ومرجعي x64 وARM64. لا يعني ذلك دعم الأنواع أو الميزات المستثناة أو اكتمال عقد الأخطاء C6.

- 2026-12-29: U2-1 NOVA Text grammar and language reference (design/spec): added `docs/NOVA-LANGUAGE.md` as the v0.1 grammar/lowering/limits reference for the implemented NOVA Text parser (module/graph/input/const/node/out/capability/using/require/ensure/adjusted_only/repeat, loop/region attributes), plus `tests/test_text_grammar.py` verifying documented constructs, limits, lowering shape, and real example parsing. No new execution model. · U2-1 مرجع قواعد ولغة NOVA Text (تصميم/مواصفة): إضافة `docs/NOVA-LANGUAGE.md` كمرجع v0.1 للقواعد/الخفض/الحدود لمحلل NOVA Text المنفذ (module/graph/input/const/node/out/capability/using/require/ensure/adjusted_only/repeat وسمات loop/region)، مع `tests/test_text_grammar.py` للتحقق من التركيبات والحدود وشكل الخفض وتحليل الأمثلة الحقيقية. دون نموذج تنفيذ ثانٍ.
- 2026-12-29: U2-3 bounded runtime control flow (bounded slice complete; CI verified): `core.loop.fold` provides scalar state-transition loops with explicit iteration/work limits and fail-closed limit errors; `core.region.if` validates both branches and executes only the selected pure scalar branch. `tests/test_control_flow.py` covers interpreter, compiled-Python and WASM (when Node is available), budget/iteration failures and receipt replay. Full CI run [52590030253](https://github.com/md1god/NOVA/actions/runs/52590030253) passed Python 3.10/3.12/3.13 and both f64 oracle architectures. Functions, recursion, nested loops, effects in loop bodies and general concurrency remain out of scope.
- 2026-12-29: U2-6 NOVA Text lowering preservation (implemented subset; CI verified): `parse_text` lowers to the existing versioned `nova.graph/0.1` Core representation; interpreter, compiled-Python and receipt verification use the same semantic graph, with no text-only runtime. `tests/test_text_lowering.py` verifies registered operation IDs, graph validation, execution parity and receipt replay. Full CI run [52590030253](https://github.com/md1god/NOVA/actions/runs/52590030253) passed Python 3.10/3.12/3.13. This closes lowering preservation for NOVA Text v0.1's implemented subset, not general-purpose language completeness.
- 2026-12-29: **Historical provider-preflight attempt:** scheduled run [52528623715](https://github.com/md1god/NOVA/actions/runs/52528623715) failed before any task started because only 1 of 17 candidate models passed preflight, below the required quorum of 3 (one author plus two independent reviewers). The observed quota, rate-limit and upstream failures were recorded at that time; the review quorum was not weakened. The current Autopilot state is recorded in the dated status snapshot above. See `docs/changes/AUTOPILOT-PROVIDER-STATUS.md`.

- 2026-12-30: U0-2 roadmap/documentation reconciliation: the earlier refresh was based on `main` at `43f94d66` after PR #442. PR #442's U3-2 borrow-state contract hardening remains merged and CI verified. The U2-5 LSP hardening (including the diagnostic fan-out cap) was merged in PR #439. S1-4's bounded WASM memory planner and row-major `f64[]` transpose are now merged in PR #480 and passed exact-head CI run [52775715773](https://github.com/md1god/NOVA/actions/runs/52775715773); matrix multiplication remains unsupported, so S1-4 is partial. This snapshot does not claim the full roadmap is complete. · مواءمة U0-2 لخارطة الطريق والتوثيق: استند التحديث السابق إلى `main` عند `43f94d66` بعد PR #442. وما زال تقوية عقد استعارة U3-2 في PR #442 مدمجًا ومتحققًا عبر CI. ودُمجت تقوية LSP للمهمة U2-5، بما فيها الحد من تضخم التشخيصات، في PR #439. أما S1-4 فقد دُمج مخطط ذاكرة WASM المحدود ونقل مصفوفات `f64[]` بترتيب الصفوف في PR #480 واجتاز CI للرأس النهائي؛ ويظل ضرب المصفوفات غير مدعوم، لذا فالمهمة جزئية. لا يعني هذا التحديث اكتمال خارطة الطريق كاملة.

- 2026-12-29: U2-5 language tooling (implemented, partial; merged): the canonical formatter/linter/LSP share the NOVA Text parser and Core validator. PR #439 merged structural JSON-depth preflight, duplicate header/key rejection, bounded document storage, safe malformed-change handling, and an 8,192-style-diagnostic fan-out cap with an explicit truncation marker. The input-hardening CI run [52595721203](https://github.com/md1god/NOVA/actions/runs/52595721203) passed Python 3.10/3.12/3.13 and x64/ARM64 f64 oracles. Workspace indexing, completion, refactoring, semantic tokens and debugger remain unimplemented.

- 2026-12-29: S2-1 compiled-Python cancellation cleanup regression (CI verified): `execute_module_compiled(..., cancelled=..., auto_release_capabilities=True)` rejects before the effect and still closes/revokes the host capability. PR #434 full CI run 52590030253 passed 1467 tests on Python 3.10/3.12/3.13 (five optional skips) and both f64 oracle architectures. Cleanup remains opt-in and S2-1 remains partial. · اختبار تنظيف S2-1 عند إلغاء Python المترجمة (متحقق عبر CI): يُرفض التنفيذ قبل الأثر وتُغلق الصلاحية وتُلغى؛ نجح CI على نسخ Python الثلاث ومرجعي f64. ويبقى التنظيف اختياريًا والمهمة جزئية.

- 2026-12-29: U3-1 memory-model decision (design/spec, partial by stage): compared ownership/borrowing, memory regions/arenas, reference counting, and tracing GC against NOVA constraints (determinism, receipts, explicit effects/capabilities, browser/WASM portability). Recommended direction: deterministic ownership + explicit borrowing and scoped regions as core contract; explicit opt-in RC only for acyclic shared cases; tracing GC excluded from core semantics. No runtime implementation. See docs/design/memory-model-decision.md and docs/changes/U3-1.md. · قرار نموذج الذاكرة U3-1 (تصميم/مواصفة، وجزئي بحسب المرحلة): قورنت الملكية والاستعارة ومناطق الذاكرة/الساحات والعدّ المرجعي وجامع القمامة التتبعي بمتطلبات NOVA، ومنها الحتمية والإيصالات والتأثيرات والصلاحيات الصريحة وقابلية النقل إلى المتصفح وWASM. والتوجه الموصى به هو الملكية الحتمية مع استعارة صريحة ومناطق محددة النطاق بوصفها العقد الأساسي، مع إتاحة العدّ المرجعي اختياريًا لحالات المشاركة غير الدورية فقط، واستبعاد جامع القمامة التتبعي من الدلالات الأساسية. لا يوجد تنفيذ وقت تشغيل لهذا القرار. راجع `docs/design/memory-model-decision.md` و`docs/changes/U3-1.md`.

- 2026-12-29: U3-2 memory-safety contract model (design/spec + executable model, partial by stage): specified lifetimes, allocation, layout, aliasing, atomics and unsafe boundaries. A follow-up hardens the model so lifetime state and borrow counters must agree; ending a borrow from an inconsistent, moved or dropped state cannot restore `live`; borrow counts must be plain integers, not booleans or floats. This remains a contract model, not a runtime borrow checker/allocator/atomic runtime/FFI implementation. See `docs/design/memory-safety-contract.md` and `docs/changes/U3-2.md`. · نموذج عقد سلامة الذاكرة U3-2 (تصميم/مواصفة + نموذج تنفيذي، جزئي ضمن المرحلة): يحدد الأعمار والتخصيص والتخطيط والاستعارة والذرات وحدود unsafe. وتمنع متابعة الإصلاح عدم اتساق حالة العمر مع عدّادات الاستعارة أو إعادة قيمة منقولة/محذوفة إلى live عند إنهاء الاستعارة؛ وما زال هذا نموذج عقد لا مدقق استعارة أو مخصص ذاكرة في وقت التشغيل.


- 2026-12-29: S3-2 File.Read/Audio.Read (partial, File.Read first): fail-closed capability-gated core.file.read.bytes is implemented/tested (explicit scoped grant, traversal/symlink/absolute rejection, bounded reads with descriptor-relative no-follow opens that block symlink-swap TOCTOU escapes on supported POSIX hosts; unsupported hosts fail closed) in interpreter/pybackend/CLI; Audio.Read and broader C8 scope/expiry/delegation wire format remain blocked by spec deps. See docs/changes/S3-2.md and docs/proposals/S3-2.md. · S3-2 قراءة الملفات/الصوت (جزئي، File.Read أولًا): عملية core.file.read.bytes منفذة/مختبرة بفشل-مغلق ومنح صلاحية صريحة ذات نطاق ورفض traversal/symlink/المسارات المطلقة والحدود؛ Audio.Read وبقية صيغة نطاق/انتهاء/تفويض C8 ما زالت محجوبة بتبعيات المواصفة. راجع docs/changes/S3-2.md وdocs/proposals/S3-2.md.

- 2026-12-29: U0-4 release/version/contribution/RFC/evidence policies defined (policy docs + tests; no roadmap checkbox change). · U0-4: وُضعت سياسات الإصدار والترقيم والمساهمة وطلبات التغيير (RFC) والأدلة، وأُرفقت بها الوثائق والاختبارات؛ ولم يتغير أي مربع إنجاز في خارطة الطريق.

- 2026-12-29: U0-3 compatibility baseline (recorded): v0.1 conformance corpus frozen as a machine-readable baseline (146 cases; interpreter/python 146/146 pass, wasm 102/146 pass + 44 unsupported) with recorded CI-equivalent run evidence. · خط أساس التوافق U0-3 (مسجّل): تجميد سلوك v0.1 في سجل آلي (146 حالة؛ interpreter/python 146/146 ناجحة، wasm 102/146 ناجحة + 44 غير مدعومة) مع دليل تشغيل مكافئ لـCI.

- 2026-12-29: S2-5 oracle calibration extension (partial): added an independent exact-Fisher oracle grid for two-proportion power/MDE (null/endpoint/signed-seed/MDE-boundary cases); S2-5 remains partial (broader calibration + WASM scope). · توسيع معايرة S2-5 (جزئي): إضافة شبكة تحقق مقابل oracle مستقل (Fisher الدقيق) لحالات power/MDE تشمل null/endpoint/boundary؛ S2-5 يبقى جزئيًا.

- 2026-12-29: S2-4 Explorer structural permutation conformance (partial): Python port reproduces MDM1.org Explorer structural permutation test (FNV-1a/xorshift32/Fisher-Yates/BH) and matches a fixture generated from Explorer's own JS; regeneration script included. · توافق اختبار التبديل البنيوي من Explorer (جزئي): منفذ Python يطابق خوارزمية Explorer (FNV-1a/xorshift32/Fisher-Yates/BH) ويتطابق مع fixture مُولّد من كود Explorer JS؛ مع سكربت إعادة توليد.

- 2026-12-29: S2-3 browser deterministic stats (partial): browser verifier replays `var.sample`/`std.sample`/`append`, `corr.pearson`, and `cohens_d` with Python-vs-browser receipt parity (large-magnitude Pearson scaling case included); PRNG-dependent stats and WASM remain unsupported. · إحصاءات S2-3 الحتمية في المتصفح (جزئي): يعيد المتصفح تشغيل `var.sample`/`std.sample`/`append` و`corr.pearson` و`cohens_d` مع تطابق إيصالات Python-vs-browser؛ تبقى إحصاءات PRNG وWASM غير مدعومة.

- 2026-12-29: S2-1 execution-scope auto-release (partial): `execute_module`/`execute_module_compiled` accept opt-in `auto_release_capabilities=True` to release granted capabilities deterministically on success/error (original execution error wins); default unchanged. · تنظيف تلقائي اختياري لنطاق التنفيذ في S2-1 (جزئي): يقبل `execute_module`/`execute_module_compiled` الخيار `auto_release_capabilities=True` لتحرير القدرات بترتيب حتمي عند النجاح/الخطأ مع الحفاظ على خطأ التنفيذ الأصلي؛ السلوك الافتراضي لم يتغير.

- 2026-12-29: S2-3 browser deterministic rank/Spearman parity (partial): browser verifier replays `core.f64a.rank`, `core.f64a.corr.spearman`, `core.stats.scan.corr.r`, and `core.stats.scan.spearman.r` with Python-matching corr scaling/exact-sum behavior; seeded Python-vs-browser receipt tests cover ties, large-magnitude scaling, scans, and invalid inputs; PRNG-dependent stats and WASM remain unsupported. · تكافؤ المتصفح الحتمي لرتب/سبيرمان في S2-3 (جزئي): يعيد المتصفح تشغيل `core.f64a.rank` و`core.f64a.corr.spearman` و`core.stats.scan.corr.r` و`core.stats.scan.spearman.r` مع سلوك مطابق لـPython؛ وتغطي الاختبارات التعادل والحالات كبيرة المقدار والمسح والمدخلات غير الصالحة؛ وتبقى إحصاءات PRNG وWASM غير مدعومة.

- 2026-12-29: S2-5 browser parity (partial): browser verifier now replays bounded seeded two-proportion power and MDE with the exact SplitMix64 stream, exact rational Fisher decisions against exact binary64 alpha, and common-random-numbers bisection (5,000,000-work-unit replay cap); seeded Python-vs-browser edge-grid, invalid-input, and cap tests pass; WASM remains unsupported. · تكافؤ المتصفح لـS2-5 (جزئي): يعيد متحقق المتصفح الآن تشغيل قدرة اختبار النسبتين والحد الأدنى للأثر المبذورتين ومحدودتي العمل بتدفق SplitMix64 الدقيق وقرارات Fisher الكسرية الدقيقة مقابل alpha الثنائية الدقيقة والبحث الثنائي بأرقام عشوائية مشتركة (سقف إعادة تشغيل 5,000,000 وحدة عمل)؛ وتنجح اختبارات شبكة الحالات الحدية والمدخلات غير الصالحة والسقف بين Python والمتصفح؛ ويبقى WASM غير داعم.

- 2026-12-29: Final docs audit batch 9 (README/FINDINGS): README.md (1704 lines) and FINDINGS.md (876 lines) reviewed line-by-line; mangled Arabic placeholder text in recent audit-log entries restored to UTF-8; stale cross-document status claims corrected; no confirmed code bug; docs hygiene checks pass. Ledger pending now 0. · تدقيق الوثائق الأخير الدفعة 9 (README/FINDINGS): مراجعة README.md وFINDINGS.md سطرًا بسطر، وإصلاح النص العربي المشوّه في سجلات التدقيق الأخيرة، وتصحيح ادعاءات الحالة المتقادمة بين الوثائق؛ لا عيب مؤكد في الشيفرة، ونجحت فحوص نظافة الوثائق؛ المعلّق في السجل الآن 0.

- 2026-12-29: Audit remaining code/tests batch 12 (648 lines): 16 unittest modules 39 tests PASS, JS sqrt oracle 140 inputs PASS, verify/verify_many exit 0, pyproject TOML OK. · تدقيق الدفعة 12 المتبقية من الشيفرة والاختبارات: 16 وحدة اختبار و39 اختبارًا ناجحًا، ومرجع الجذر التربيعي بـ140 مدخلًا ناجحًا، وفحص verify/verify_many بالرمز 0، وTOML سليم.

- 2026-12-29: Audit src/tests batch 11 (1438 lines): 23 test modules py_compile+unittest PASS (87 tests). · تدقيق الدفعة 11 من src/tests: 23 وحدة اختبار تُصرّف وتنجح (87 اختبارًا).

- 2026-12-29: Audit src/tests batch 10 (1510 lines): 15 test modules + JSON fixture + JS f64 oracle harness verified; 89+2 Python tests OK, JS oracle 2028 checks + sqrt 140 inputs PASS. · تدقيق الدفعة 10 من src/tests: 15 وحدة اختبار وملف JSON ومحرّك مرجع f64، ونجاح 89+2 اختبار Python و2028 فحصًا لمرجع f64 و140 مدخلًا لمرجع الجذر التربيعي.

- 2026-12-29: Audit src/tests batch 9 (1587 lines): 11 test modules py_compile+unittest PASS (254 tests). · تدقيق الدفعة 9 من src/tests: 11 وحدة اختبار تُصرّف وتنجح (254 اختبارًا).

- 2026-12-29: Audit src/tests/scripts batch 8 (1578 lines): 7 tests + perf_baseline.py compile/run PASS (67 tests, 1 skipped). · تدقيق الدفعة 8 من src/tests/scripts: 7 ملفات اختبار وتشغيل perf_baseline.py ناجح (67 اختبارًا، وتخطٍّ واحد).

- 2026-12-29: Audit src/tests/scripts batch 7 (1772 lines): 7 test modules + repro_benchmark.py compile/run PASS (81 tests, 2 skipped). · تدقيق الدفعة 7 من src/tests/scripts: 7 وحدات اختبار وتشغيل repro_benchmark.py ناجح (81 اختبارًا، وتخطيان).

- 2026-12-29: Audit src/tests batch 6 (2357 lines): 8 test modules py_compile+unittest PASS (109 tests, 2 skipped). · تدقيق الدفعة 6 من src/tests: 8 وحدات اختبار تُصرّف وتنجح (109 اختبارات، وتخطيان).

- 2026-12-29: S5-5 documented proof-system evaluation added (proposal only; no tool selected/installed). · أُضيف تقييم موثّق لأنظمة الإثبات لـS5-5 (اقتراح فقط؛ لم تُختر أو تُثبّت أي أداة).

- 2026-12-29: Registry reconciliation: S2-4/S4-4/S4-6 set to done with verified evidence notes; S0-1/S5-5/S5-6 kept blocked with explicit reasons. · توحيد السجل: اعتماد S2-4/S4-4/S4-6 منجزة مع ملاحظات أدلة متحققة، وإبقاء S0-1/S5-5/S5-6 محجوبة بأسباب صريحة.

- 2026-12-29: Audit src/tests/scripts batch 4 (2634 lines): nova_orchestrator.py py_compile + 4 test modules PASS (126 tests). · تدقيق الدفعة 4 من src/tests/scripts: تصريف nova_orchestrator.py ونجاح 4 وحدات اختبار (126 اختبارًا).

- 2026-12-29: Audit src/tests batch 3 (2408 lines): numeric/numeric_properties/independent_verifier/browser_verifier py_compile+unittest PASS (118 tests). · تدقيق الدفعة 3 من src/tests: تصريف ونجاح numeric/numeric_properties/independent_verifier/browser_verifier (118 اختبارًا).

- 2026-12-29: Audit src/tests batch 2 (2238 lines): test_autopilot/test_wasm/test_nova_orchestrator py_compile+unittest PASS (135 tests, 2 skipped). · تدقيق الدفعة 2 من src/tests: تصريف ونجاح test_autopilot/test_wasm/test_nova_orchestrator (135 اختبارًا، وتخطيان).

- 2026-12-29: Audit src/tools batch 1: `tools/autopilot_tasks.json` (3861 lines) structurally validated (JSON parse, 125 tasks, unique IDs). No confirmed bug. · تدقيق الدفعة 1 من src/tools: تحقق بنيوي من tools/autopilot_tasks.json (3861 سطرًا، JSON صالح، 125 مهمة بمعرّفات فريدة). لا عيب مؤكد.

- 2026-12-29: Audit docs/examples/conformance/benchmarks/spec batch 8 (final tail, 65 files, 1222 lines): JSON parsed, NOVA load_module OK, md red-flag scan. No confirmed bug. Scope pending now 0. · تدقيق الدفعة 8 من docs/examples/conformance/benchmarks/spec (الجزء الأخير، 65 ملفًا، 1222 سطرًا): JSON صالح، وتحميل NOVA عبر load_module ناجح، وفحص علامات markdown. لا عيب مؤكد؛ المعلّق في النطاق الآن 0.

- 2026-12-29: Audit docs/conformance/examples batch 7 (27 files, 1517 lines): JSON/schema parse + nova load_module + md chunk review. No confirmed bug. · تدقيق الدفعة 7 من docs/conformance/examples (27 ملفًا، 1517 سطرًا): تحقق JSON/schema وتحميل NOVA ومراجعة markdown. لا عيب مؤكد.

- 2026-12-29: Audit docs/spec/bench/examples batch 6 (17 files, 1504 lines): py_compile/load_module/JSON parse + md chunk review. No confirmed bug. · تدقيق الدفعة 6 من docs/spec/bench/examples (17 ملفًا، 1504 سطرًا): تصريف/تحميل/تحقق JSON ومراجعة markdown. لا عيب مؤكد.

- 2026-12-29: Audit docs/spec/security batch 5 (14 files, 1527 lines): report.json parsed + md chunk-reviewed. No confirmed bug. · تدقيق الدفعة 5 من docs/spec/security (14 ملفًا، 1527 سطرًا): تحقق report.json ومراجعة markdown. لا عيب مؤكد.

- 2026-12-29: Audit docs/spec/bench/examples batch 4 (10 files, 1560 lines): load_module/py_compile/JSON parse + md chunk review. No confirmed bug. · تدقيق الدفعة 4 من docs/spec/bench/examples (10 ملفات، 1560 سطرًا): تحميل/تصريف/تحقق JSON ومراجعة markdown. لا عيب مؤكد.

- 2026-12-29: Audit docs/examples/bench batch 3 (8 files, 1630 lines): md chunk-reviewed (core-v1/S0-2/proof/blockers), NOVA modules load_module OK, bench py_compile OK, parallel-status JSON parsed. No confirmed bug. · تدقيق الدفعة 3 من docs/examples/bench (8 ملفات، 1630 سطرًا): مراجعة markdown وتحقق وحدات NOVA وتصريف bench وتحقق JSON. لا عيب مؤكد.

- 2026-12-29: Audit docs/spec/examples batch 2 (8 files, 2268 lines): JSON parsed (feature-status/report/proof schema) + md chunk-reviewed (spec/roadmap/audit-baseline/journal/S4-2 design). No confirmed bug. · تدقيق الدفعة 2 من docs/spec/examples (8 ملفات، 2268 سطرًا): تحقق JSON ومراجعة markdown (المواصفة والخارطة والأساس والسجل وتصميم S4-2). لا عيب مؤكد.

- 2026-12-29: Audit docs/examples batch 1 (2744 lines): reviewed ROADMAP-UNIVERSAL.md/ar, task-registry.json (JSON parse), stage1_discovery.nova (load_module). No confirmed bug. · تدقيق الدفعة 1 من docs/examples (2744 سطرًا): مراجعة ROADMAP-UNIVERSAL.md/ar وتحقق task-registry.json وتحميل stage1_discovery.nova. لا عيب مؤكد.

- 2026-12-29: Audit receipts batch 5: verified 2 receipts (stage2_holdout 1889 lines, iris 1248 lines) with `nova.receipt.verify_receipt` (0 errors each); ledger updated. · تدقيق دفعة الإيصالات 5: التحقق من إيصالين (stage2_holdout وiris) عبر nova.receipt.verify_receipt بلا أخطاء، وتحديث السجل.

- 2026-12-29: Audit receipts batch 4: verified `examples/experiments/muqattaat/pooled.receipt.json` (4889 lines) with `nova.receipt.verify_receipt` (0 errors); ledger updated. · تدقيق دفعة الإيصالات 4: التحقق من examples/experiments/muqattaat/pooled.receipt.json عبر nova.receipt.verify_receipt بلا أخطاء، وتحديث السجل.

- 2026-12-29: Audit receipts batch 3: verified `examples/experiments/diabetes-scan/diabetes.receipt.json` (6697 lines) with `nova.receipt.verify_receipt` (0 errors); ledger updated. · تدقيق دفعة الإيصالات 3: التحقق من examples/experiments/diabetes-scan/diabetes.receipt.json عبر nova.receipt.verify_receipt بلا أخطاء، وتحديث السجل.

- 2026-12-29: Audit receipts batch 2: verified `examples/experiments/muqattaat/muqattaat.receipt.json` (7280 lines) with `nova.receipt.verify_receipt` (0 errors); ledger updated. · تدقيق دفعة الإيصالات 2: التحقق من examples/experiments/muqattaat/muqattaat.receipt.json عبر nova.receipt.verify_receipt بلا أخطاء، وتحديث السجل.

- 2026-12-29: Audit receipts batch 1: verified `examples/experiments/quran-explore/stage1_discovery.receipt.json` (12710 lines) with `nova.receipt.verify_receipt` (0 errors); ledger updated. · تدقيق دفعة الإيصالات 1: التحقق من examples/experiments/quran-explore/stage1_discovery.receipt.json عبر nova.receipt.verify_receipt بلا أخطاء، وتحديث السجل.

- 2026-12-29: Autopilot chaining: workflow records main SHA before run and dispatches `autopilot.yml` again only on success when `origin/main` advanced to an `auto(` commit. Schedule/triggers/concurrency/job-if unchanged. · تسلسل autopilot: يسجّل سير العمل بصمة main قبل التشغيل، ثم يعيد إطلاق autopilot.yml فقط عند النجاح وتقدّم origin/main إلى commit تبدأ رسالته بـauto(؛ دون تغيير المشغّلات/التزامن/الشرط.

<div dir="rtl" lang="ar">

NOVA مشروع معماري تجريبي يبحث عن عقد تنفيذ أوضح وأكثر صراحة بين البرامج وأجهزة الكمبيوتر.

المشروع ليس مجرد لغة برمجة عامة جديدة بقواعد كتابة مختلفة. نحن ندرس تمثيل البرنامج كرسم بياني من العمليات ذات الأنواع المحددة، بحيث تكون مدخلات كل عملية ومخرجاتها واعتمادياتها وآثارها ومتطلبات صلاحياتها واضحة. الهدف طويل المدى هو جعل البرامج أسهل في الفحص والتحقق والجدولة والتحويل إلى أهداف عتادية مختلفة.

> **الحالة: نموذج أولي تجريبي v0.1.** يحتوي المستودع على مدقّق لتمثيل بياني مُرقّم الإصدارات، ومفسّر مرجعي وواجهة تنفيذ بلغة Python، وصياغة محدودة باسم NOVA Text، وعمليات مفردة للأنواع `i32` و`i64` و`u64` و`f64` والقيم المنطقية وعمليات `str` محدودة، وعمليات علمية على مصفوفات أحادية البعد من `f64[]`، وامتداد تجريبي محدود للحلقات العددية، ومتحقق إيصالات في المتصفح لنطاق دعم أضيق. ويتضمن أيضًا مسار AOT أصليًا تجريبيًا محدودًا (`nova-native`) يحوّل جزءًا من `i32`/`bool` إلى C11 ثم يستدعي مترجم C المضيف. هذا ليس مترجمًا عامًا؛ فالأنواع الأخرى والتحكم المتقدم والربط والواجهات الثنائية ما زالت خارج نطاقه. لكل منفّذ حدود موثقة واختبارات خاصة به؛ وهذه الميزات لا تجعل NOVA بعدُ لغة عامة جاهزة للإنتاج. ليست NOVA مترجمًا إنتاجيًا أو بيئة عزل آمنة أو نظام إثبات رسمي، ولم يثبت أنها تحقق تحسنًا في الأداء.

</div>

- 2026-12-29: S3-2 contract correction: reconciled the dated 2026-12-25 proposal baseline with current main. Core `bytes` and the bounded `core.file.read.bytes` slice exist; Audio.Read, general C8 expiry/delegation wire format, and audio stream handles remain open. The doc regression now checks current behavior and retains explicit no-sandbox/no-determinism-overclaim assertions. · تصحيح عقد S3-2: فُصل خط الأساس التاريخي عن التنفيذ الحالي؛ نوع `bytes` وعملية File.Read المحدودة موجودان، بينما Audio.Read وبقية دورة حياة C8 ومقابض الصوت ما زالت مفتوحة.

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

- **NOVA Text:** readable authoring and review syntax. A small line-oriented v0.1 subset is implemented in `src/nova/text.py` and lowers to Core Graph JSON; see [examples/add.nova](examples/add.nova) and [examples/struct_point.nova](examples/struct_point.nova). It supports `capability NAME: Domain.Access` declarations and `name: type = op(...) using NAME` bindings for effectful nodes; the validator checks authority match and ordering. The parser supports the experimental conditional form `core.region.if(condition: flag, x: value, @then: yes_region, @else: no_region)` as well as `core.loop.fold` attributes. Source is capped at 64 MiB and 250,000 physical lines; flat literal arrays are capped at 1,000,000 elements and node calls at 64 arguments before temporary splitting. JSON module/receipt loaders reject duplicate object keys at every nesting level. Top-level NOVA Text `test "name" { ... }` blocks are collected separately from graph lowering; `nova test FILE.nova` executes their `input`/`expect` assertions through the existing Core interpreter without changing graph/receipt content. Test blocks must be at module scope and have unique names; malformed, misplaced, duplicate-name, and unterminated blocks are rejected after source preflight. Top-level `struct Name { field: type ... }` declarations and `p: Name = Name(...)` constructors lower to aliases of earlier typed graph values, without creating Core nodes or changing Core/receipt formats. Field aliases resolve in node inputs (including inlined function arguments), outputs, and `require`/`ensure` contracts; only supported scalar field types are accepted (no arrays, tensors, or unknown type names), and missing/extra/duplicate/unknown fields and type mismatches are rejected. Struct binding names cannot be reused by later graph-value declarations.
- **NOVA Core Graph:** versioned JSON interchange graph of operations, typed values, and dependencies.
- **Validator:** checks graph structure, operation identity/version, exact input names, types, value references, constants, and dependency cycles. For each graph, it schedules `requires` nodes and their dependencies before unrelated nodes, and execution stops as soon as a required boolean is false. Receipt creation validates the full module and graph selection before execution; malformed or empty graph lists, non-object graph entries, and missing/blank graph names raise controlled `NovaError` messages rather than leaking host-language exceptions. Before object construction, the shared JSON preflight rejects inputs above 500,000 lexical tokens across Core modules, receipts, CLI inputs, experiment documents, OBS archives, and conformance fixtures; the standalone orchestrator and independent receipt verifier use equivalent local guards, and the browser verifier applies the same ceiling before `JSON.parse`. The shared Python scanner also caps each JSON text at 16 MiB and nesting at 128 levels before `json.loads`, independently of the token ceiling. Both Python and browser receipt verifiers require the declared backend list to be exactly `["interpreter", "python"]`; Python replays both declared implementations, while the browser verifier checks that the declaration is accurate without claiming to execute Python. The NOVA Text parser bounds `core.loop.fold`'s decimal `max_iters` token before integer conversion; semantic validation limits it to 1–1,000,000,000 advances. It also checks the `core.region.if` attribute names and requires explicit `then` and `else` region graphs; the validator checks both branch signatures before execution.
- **Reference interpreter:** executes `i32`/`i64`/`f64` and boolean operations, `f64[]` statistics, bounded `core.loop.fold`, and the experimental pure conditional `core.region.if` ([basic example](examples/conditional_region.nova), [nested example](examples/nested_conditional_region.nova)). A loop body must output `continue` and may omit `next_<state>` for unchanged variables. A conditional statically validates both named regions but executes only the selected one; regions have explicit scalar inputs and one same-typed result, and pure conditionals may nest to 16 levels. Recursive region-reference cycles, nested loops, effects, and implicit captures are rejected (see the [support matrix](docs/support-matrix.md)).
- **Effects and capabilities (first slice):** graphs declare capabilities (`capability log: Trace.Write`) and bind effectful nodes with `using log`. The validator checks declarations, authority match, and that conflicting effects are ordered by a dependency chain; the interpreter fails closed unless the environment grants a matching, unrevoked `Capability`, re-checked at each effect. Only one effect (`trace.write`) exists.

`src/nova/capabilities.py` also provides an experimental scoped `CapabilityGrant` value: expiry checks fail closed when the caller omits a real integer clock value (booleans are rejected), and attenuation may narrow scope or shorten expiry but cannot widen scope or extend a deadline. This helper is not a general sandbox or a complete capability runtime.
- **Backends:** the experimental Python-source backend (`src/nova/pybackend.py`) lowers validated graphs and executes only the selected conditional region; the browser verifier independently replays the selected region. The experimental WebAssembly backend (`src/nova/wasm.py`) lazily lowers pure `core.region.if` branches for the `bool`/`i32`/`i64` subset, including nested branches and branches inside bounded loop bodies; other unsupported values and effects remain fail-closed. Its Node batch runner caps each batch at 1,024 jobs, 16 MiB of combined WASM binaries, and 250,000 combined signature/error-site entries before building the JSON/base64 payload; an empty batch returns without starting Node. These are host-side resource bounds, not a Node sandbox. Native AOT is also available as a restricted experimental bootstrap: `nova-native` validates a scalar `i32`/`bool` Core subset, emits C11, and invokes the host C compiler. This is not a general-purpose native compiler; LLVM/MLIR/Cranelift selection, broader type/control-flow coverage, stable ABI/FFI, cross-compilation, and debug information remain future work. Run `nova-conformance conformance --backend native` to compare the scalar subset against shared fixtures; features outside the subset are reported as skipped, never counted as passes. PR CI run [52561970159](https://github.com/md1god/NOVA/actions/runs/52561970159) verified 95/146 Native cases, 51 unsupported skips, and zero failures on Python 3.10/3.12/3.13. Runtime errors remain human-readable and are not yet the full stable C6 cross-backend payload contract. GPU lowering remains unimplemented (see [docs/support-matrix.md](docs/support-matrix.md)).

See [Architecture](docs/architecture.md) and the [v0.1 draft specification](spec/NOVA-IR-v0.1.md).

The next semantic design phase is tracked in the [NOVA Core v1 semantic blueprint](docs/CORE-V1-SEMANTIC-DESIGN.md). The new [proof-artifact RFC](docs/PROOF-ARTIFACTS-001.md), with a proposed [JSON envelope schema](docs/schemas/nova-proof-artifact-0.1.schema.json), separates reproducible receipts and runtime contracts from future machine-checked proofs; both are design-only and no proof checker is implemented. Comparative research, including Anthropic's Rattle, is recorded in the [language research matrix](docs/LANGUAGE-RESEARCH-MATRIX.md). The [control-flow RFC](docs/RFC-CONTROL-FLOW-001.md) remains a draft for broader control-flow semantics; the experimental `core.region.if` and bounded `core.loop.fold` described above are implemented only for their validated subsets.


<div dir="rtl" lang="ar">

**طبقات المعمارية**

- **NOVA Text:** صيغة مقروءة للتأليف والمراجعة. يوجد محلّل لمجموعة فرعية صغيرة في `src/nova/text.py` يحوّلها إلى Core Graph JSON؛ انظر [examples/add.nova](examples/add.nova). يدعم إعلان الصلاحيات `capability NAME: Domain.Access` وربط العقد ذات الأثر بها عبر `using NAME`، ويتحقق المدقق من تطابق السلطة وترتيب الآثار. كما يدعم صيغة الشرط التجريبية `core.region.if(condition: flag, x: value, @then: yes_region, @else: no_region)`، إلى جانب خصائص `core.loop.fold`. يحد مصدر NOVA Text إلى 64 MiB و250,000 سطر فعلي، والمصفوفات المسطحة إلى مليون عنصر، وحجج العقدة إلى 64 قبل إنشاء الأجزاء المؤقتة. كما يرفض محمّلا وحدات JSON والإيصالات مفاتيح الكائن المكررة في أي مستوى بدل اعتماد آخر قيمة بصمت. وتدعم NOVA Text كتل اختبار عليا من الشكل `test "name" { ... }` تنفذ عبر `nova test FILE.nova` دون تغيير الرسم أو الإيصال، مع رفض الكتل خارج مستوى الوحدة والأسماء المكررة والكتل المشوهة أو غير المكتملة بعد فحص حدود المصدر. كما تدعم تعريفات `struct` ومنشئاتها خفضًا وقت التحليل إلى مراجع للقيم السابقة ذات الأنواع المطابقة، دون إنشاء عقد Core أو تغيير صيغته أو صيغة الإيصالات؛ وتُحل مراجع الحقول في مدخلات العقد (بما في ذلك معاملات الدوال المضمنة) ومخرجات الرسم وعقود `require` و`ensure`. ويقتصر نوع الحقل على الأنواع القياسية المدعومة دون المصفوفات أو الموترات أو أسماء الأنواع غير المعروفة، وتُرفض الحقول الناقصة أو الزائدة أو المكررة أو غير المعروفة وعدم تطابق الأنواع، كما لا يجوز إعادة استخدام اسم ربط البنية لتعريف قيمة أخرى لاحقة في الرسم.
- **NOVA Core Graph:** رسم بياني وسيط بصيغة JSON، ذي إصدار، يصف العمليات والقيم ذات الأنواع والاعتماديات.
- **المدقّق:** يتحقق النموذج الأولي من بنية الرسم، وهوية العملية وإصدارها، وأسماء المدخلات الدقيقة، والأنواع، ومراجع القيم، والثوابت، ودورات الاعتماديات. ويرتّب عقد `requires` وكل تبعياتها قبل العقد المستقلة، ويتوقف التنفيذ فور فشل قيمة منطقية مطلوبة. كما يتحقق إنشاء الإيصالات من الوحدة واختيار الرسم قبل التنفيذ؛ وتُرفض قوائم الرسوم المفقودة أو الفارغة، وعناصر الرسم غير الكائنية، والأسماء المفقودة أو الفارغة برسائل `NovaError` مضبوطة بدل تسريب استثناءات لغة Python. وقبل إنشاء كائنات JSON، يرفض الفحص المشترك المدخلات التي تتجاوز 500,000 رمز في وحدات Core والإيصالات ومدخلات CLI ومستندات التجارب وأرشيف OBS وملفات المطابقة؛ وتستخدم أداة التنسيق والمدقق المستقل حارسين محليين مكافئين، كما يطبق متحقق المتصفح الحد نفسه قبل `JSON.parse`. كما يحد الماسح المشترك في Python كل نص JSON إلى 16 MiB والتداخل إلى 128 مستوى قبل `json.loads`، بصورة مستقلة عن حد عدد الرموز. ويشترط متحققا الإيصالات في Python والمتصفح أن تكون قائمة المنفّذات المعلنة مطابقة تمامًا لـ `["interpreter", "python"]`؛ يعيد متحقق Python تشغيل المنفّذين، بينما يتحقق متصفح الويب من صحة الإعلان دون الادعاء بأنه يشغّل Python. ويقيّد محلّل NOVA Text عدد أرقام `max_iters` قبل تحويلها إلى عدد صحيح؛ ثم يفرض التحقق الدلالي حدًا من 1 إلى 1,000,000,000 دورة متقدمة. كما يتحقق من وجود منطقتي `then` و`else` في `core.region.if`، ويفحص المدقق توقيعيهما قبل بدء التنفيذ.
- **المفسّر المرجعي:** ينفّذ عمليات `i32` و`i64` و`f64` والعمليات المنطقية، وإحصاء `f64[]`، والحلقة المحدودة `core.loop.fold` والشرط التجريبي `core.region.if` (انظر [مثال الشرط المتداخل](examples/nested_conditional_region.nova)). يتحقق من منطقتي الشرط، لكنه ينفّذ المختارة فقط؛ ولكل منطقة مدخلات مفردة صريحة ومخرج واحد من النوع نفسه. يمكن تداخل الشروط الخالصة حتى 16 مستوى، مع رفض دورات مراجع الرسوم والحلقات المتداخلة والآثار والالتقاط الضمني. وتحتفظ حالة الحلقة غير المتغيرة بقيمتها عند حذف `next_<state>` (انظر [مصفوفة الدعم](docs/support-matrix.md)).
- **الآثار والصلاحيات (شريحة أولى):** يعلن الرسم صلاحيات (`capability log: Trace.Write`) ويربط العقد ذات الأثر بها عبر `using log`. يتحقق المدقّق من الإعلانات وتطابق السلطة وترتيب الآثار المتعارضة بسلسلة اعتماد، ويفشل المفسّر مغلقًا ما لم تمنح البيئة صلاحية مطابقة وغير ملغاة، ويعيد فحصها عند كل أثر. يوجد أثر واحد فقط (`trace.write`).

يوفر `src/nova/capabilities.py` أيضًا قيمة تجريبية `CapabilityGrant` محددة النطاق: يفشل فحص الانتهاء مغلقًا عند غياب ساعة صحيحة من نوع عدد صحيح فعلي (ولا تُقبل القيم المنطقية)، ويسمح التضييق بتقليص النطاق أو تقصير المهلة فقط، دون توسيع الصلاحية أو تمديد انتهائها. هذا المساعد ليس صندوق عزل عامًا ولا تنفيذًا متكاملًا لنظام الصلاحيات.
- **واجهات الترجمة:** يدعم Python backend تنفيذ المنطقة المختارة فقط، كما يعيد متحقق المتصفح تنفيذها بصورة مستقلة. وينفّذ WASM فروع `core.region.if` الخالصة بشكل كسول ضمن الأنواع `bool` و`i32` و`i64`، بما في ذلك التداخل والشروط داخل أجسام الحلقات المحدودة؛ وتظل الأنواع والآثار غير المدعومة مرفوضة. يحد مشغّل Node دفعات WASM إلى 1,024 مهمة و16 MiB من إجمالي الثنائيات و250,000 مدخل توقيع/موقع خطأ قبل إنشاء حمولة JSON/base64؛ كما تعيد الدفعة الفارغة قائمة فارغة دون تشغيل Node. هذه حدود موارد على جهة المضيف وليست صندوق عزل لـNode. أما التحويل إلى CPU وGPU فما زال عملًا مستقبليًا.

اقرأ [وثيقة المعمارية](docs/architecture.md) و[مسودة مواصفات v0.1](spec/NOVA-IR-v0.1.md).

وتابع [مخطط Core v1](docs/CORE-V1-SEMANTIC-DESIGN.md)، و[مسودة تدفق التحكم](docs/RFC-CONTROL-FLOW-001.md)، و[مسودة شهادات الإثبات](docs/PROOF-ARTIFACTS-001.md) و[مخطط JSON المقترح](docs/schemas/nova-proof-artifact-0.1.schema.json). مسودة الإثبات تفصل بين إعادة تنفيذ الإيصالات والعقود وقت التشغيل وبين البراهين الآلية المستقبلية؛ وهي تصميم فقط ولم يُنفَّذ مدقق براهين بعد. كما يدرس [جدول أبحاث اللغات](docs/LANGUAGE-RESEARCH-MATRIX.md) لغة Rattle من Anthropic، خصوصًا العقود وإثباتات الترجمة وحدود قاعدة الثقة.

</div>


## Capability expiry and attenuation hardening

PR #679 changes expiring capability grants to fail closed when the caller omits the clock, and validates every attenuated grant before returning it. Regression tests were added; exact-head CI is pending. Callers must still supply a trusted current timestamp.

## Experimental integration with Explorer

A bridge in [Explorer](https://github.com/md1god/MDM1.org/tree/main/Explorer) archives multi-model discovery runs, acoustic measurements, hypotheses, and provenance in portable project records.

- The archive formats `NOVA-OBS/0.1` and `NOVA-OBS-ARCHIVE/0.1` are separate from the executable NOVA Core Graph.
- The bridge preserves raw observations, measurements, hypotheses, provenance, and limitations; it does not assign universal meanings to numbers or signals.
- This does not mean the current NOVA interpreter can execute or understand sensor streams, nor that Explorer translates bird, plant, or inanimate communication.
- NOVA includes an experimental read-only archive validator (`nova-obs ARCHIVE.json`, implemented in `src/nova/obs.py`). It applies the shared 500,000-token JSON preflight before `json.loads`, retains the 64 MiB archive, 10,000-record, 1 MiB-per-record, and 24-level nesting limits, and traverses nesting with temporary memory proportional to depth rather than container width. It also checks the archive schema, unique IDs, duplicate/forbidden JSON keys, and finite numbers. It does not execute observations or establish that they are true or authentic; see the [integration contract](docs/explorer-integration.md). The executable archive bridge restricts graph input paths to `raw`/`measurements`, 1–32 tokens, and identifier keys no longer than 256 characters.

This creates a reproducible data-gathering path for future experiments. It does not claim to abolish mathematics, physical data encoding, or to prove a new communication language.

<div dir="rtl" lang="ar">

**التكامل التجريبي مع مستكشف Explorer**

يوجد جسر تجريبي في مشروع [مستكشف Explorer](https://github.com/md1god/MDM1.org/tree/main/Explorer) يحفظ تشغيلات الاكتشاف متعدد النماذج وقياسات الصوت والفرضيات في أرشيف مشروع قابل للتصدير.

- صيغة الأرشيف منفصلة عن رسم التنفيذ: `NOVA-OBS/0.1` و`NOVA-OBS-ARCHIVE/0.1`.
- الجسر يحفظ البيانات الخام والقياسات والفرضيات ومصدرها وحدودها؛ ولا يضع معنى عالمياً للأرقام أو الإشارات.
- هذا التكامل لا يعني أن مفسّر NOVA الحالي ينفّذ الإشارات أو يفهمها، ولا أن مستكشف يترجم لغة الطيور أو النبات أو الجماد.
- تتضمن NOVA قارئًا تجريبيًا للتحقق من الأرشيف دون تنفيذ بياناته (`nova-obs ARCHIVE.json` في `src/nova/obs.py`). يطبق فحص JSON المشترك حد 500,000 رمز قبل `json.loads`، مع حدود 64 MiB للأرشيف و10,000 سجل و1 MiB لكل سجل و24 مستوى للتداخل. يجتاز فحص العمق الحاويات تدريجياً بذاكرة مؤقتة تتناسب مع العمق لا مع عرض الحاوية، ويفحص كذلك مخطط الأرشيف وتفرّد المعرّفات ومفاتيح JSON المكررة أو المحظورة والأعداد المحدودة. لا ينفّذ الملاحظات ولا يثبت صحتها أو أصالتها؛ راجع [وثيقة التكامل](docs/explorer-integration.md). ويقصر جسر الأرشيف التنفيذي مسارات مدخلات الرسم على `raw` و`measurements`، من رمز إلى 32 رمزًا، وبمفاتيح معرّفات لا يتجاوز طولها 256 حرفًا.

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
nova examples/conditional_region.nova --input is_positive=true --input amount=41   # lazy conditional region

The [conditional-region example](examples/conditional_region.nova) passes an explicit boolean and amount to two pure branches; the unselected branch is not evaluated.
python -m unittest discover -s tests -v
~~~

The receipt CLI rejects duplicate `--input NAME=VALUE` names instead of silently choosing one value. The same rule applies to `nova` and `nova-receipt make`.

The example computes 19 + 23 and returns:

~~~json
{
  "answer": 42
}
~~~

The current interpreter supports: core.const, core.i32.add.checked, core.i32.sub.checked, core.i32.mul.checked, core.i32.add/sub/mul.wrapping (two's-complement wrap, never fail), core.i32.div.checked, core.i32.rem.checked (truncating; a zero divisor is an error, and INT_MIN rem -1 is 0), core.i32.eq/ne/lt/le/gt/ge, core.i32.to_i64, core.i64.to_i32.checked, core.u64.add/sub/mul.checked, core.u64.div/rem.checked, core.u64.eq/ne/lt/le/gt/ge, core.u64.to_i64.checked, core.i64.to_u64.checked, core.bool.and/or/not, core.bool.select, core.str.normalize_arabic.arabic_1 (versioned `arabic_1` normalization), core.input (i32/i64/u64/bool/f64/f64[]/str inputs), the effectful core.i32.trace (requires a granted Trace.Write capability), and the Track S numeric operations on f64/f64[] (arithmetic, array statistics, Pearson correlation, seeded permutation tests, bootstrap, Cohen's d, p-value adjustment, core.bool.assert; see spec sections 14 and 17). See the [support matrix](docs/support-matrix.md) for what each runtime accepts.

**Extreme-scale statistics.** Mean retains its ordinary `math.fsum` path when safe and uses an exact rational fallback (integer multiples of `2^-1074`) if an intermediate sum overflows. Sample variance and standard deviation use scaled fallbacks when finite inputs would overflow or underflow squared deviations or the variance representation. Standard deviation is computed from scaled variance components when the variance itself is outside the representable range. Cohen's d and mean-based bootstrap/permutation statistics also use overflow-resistant means. The browser verifier mirrors Python's exact-ratio fallback for `f64[] mean`; `f64[] sum` stays fail-closed near magnitude overflow. These paths cover tested finite boundary cases, not a universal numerical proof.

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

يرفض أمر إنشاء الإيصالات تكرار اسم المدخل في `--input NAME=VALUE` بدل اختيار إحدى القيم بصمت. وتسري القاعدة نفسها على الأمرين `nova` و`nova-receipt make`.

المثال يحسب 19 + 23 ويعيد:

~~~json
{
  "answer": 42
}
~~~

العمليات المدعومة حاليًا هي: core.const وcore.i32.add.checked وcore.i32.sub.checked وcore.i32.mul.checked وcore.i32.div.checked وcore.i32.rem.checked (قسمة وباقٍ بالتقريب نحو الصفر؛ المقسوم عليه صفر خطأ، و`INT_MIN / -1` خطأ في القسمة، أما `INT_MIN rem -1` فنتيجته 0) وcore.i32.to_i64 وcore.i64.to_i32.checked وcore.u64.add/sub/mul.checked وcore.u64.div/rem.checked وcore.u64.eq/ne/lt/le/gt/ge وcore.u64.to_i64.checked وcore.i64.to_u64.checked وcore.i32.add/sub/mul.wrapping (التفاف المتمم الثنائي، لا تفشل أبدًا) وcore.i32.eq/ne/lt/le/gt/ge وcore.bool.and/or/not وcore.bool.select وcore.str.normalize_arabic.arabic_1 وcore.input (مدخل i32 أو i64 أو u64 أو bool أو f64 أو f64[] أو str يقدّمه المستدعي) وcore.i32.trace ذات الأثر (تتطلب صلاحية Trace.Write ممنوحة)، وعمليات المسار S العددية على `f64`/`f64[]` (حساب وإحصاء المصفوفات وارتباط بيرسون واختبارات التبديل بالبذرة وbootstrap وCohen's d وتصحيح p وcore.bool.assert؛ انظر قسمي المواصفة 14 و17). وانظر [مصفوفة الدعم](docs/support-matrix.md) لمعرفة ما يقبله كل منفّذ.

**الإحصاء عند المقاييس العددية القصوى.** يحتفظ المتوسط بمسار `math.fsum` المعتاد عندما يكون آمنًا، ويستخدم عند فيض الجمع الوسيط حسابًا كسريًا دقيقًا لقيم binary64 بوحدات صحيحة من `2^-1074` مع تقريب واحد للنتيجة. ويستخدم التباين العيني والانحراف المعياري حسابات مطبّعة عندما تفيض مربعات الانحراف أو يتجاوز التباين نفسه نطاق التمثيل أو ينكمش إلى الصفر. كما تستخدم Cohen's d وعمليات bootstrap واختبارات التبديل المعتمدة على المتوسط حسابات مقاومة للفيض. ويطبق متحقق المتصفح الحساب النسبي الدقيق الاحتياطي نفسه لعملية `f64[] mean`؛ أما `f64[] sum` فيظل مغلقًا بأمان قرب فيض مجموع المقادير. تغطي هذه المعالجة حالات حدية مختبرة، ولا تمثل برهانًا عدديًا شاملًا.

الملف [sketches/racing.nova](sketches/racing.nova) **رسم توضيحي للتصميم وليس كود NOVA Text قابلًا للتنفيذ**. المحلّل يرفضه لأنه يستخدم `capability` وعمليات غير موجودة في v0.1.

</div>


### Native compiler and linker trust boundary

PR #686 limits compiler selection to `cc`, `gcc`, or `clang`; rejects custom `-L` search paths and rpath; and constrains extra object files to single-link regular `.o`/`.obj` files inside the trusted working directory. Exact-head CI is pending. Native compilation remains a host tool invocation, not a sandbox.

## Browser verifier (no server)

`web/index.html` verifies receipts entirely in the browser: open it from any static host (or `python -m http.server` in `web/`), paste a receipt or choose a file, and it re-executes the program with `web/nova-verify.mjs` (dependency-free; SHA-256 via Web Crypto). The same module can be imported by Explorer: `import { verifyReceiptText } from "./nova-verify.mjs"` returns `{status: "verified" | "failed" | "unsupported", problems, contracts}` (`contracts` is `none`, `holds` or `violated`).

It supports i32/i64/bool, the scalar f64 subset, basic `f64[]` operations (`core.f64a.len`, `get`, `dot`, `sum`, `mean`, `min` and `max`), and bounded `core.loop.fold` programs. Browser arrays are limited to 1,000,000 elements; loop bodies and loop state remain scalar-only, and replay is capped at 5,000,000 body-node evaluations. Integers exactly at ±2^53 remain exactly representable and are accepted in f64/f64[] positions; integers outside that range are reported as `unsupported` rather than being rounded or misclassified as invalid. Remaining array operations, other PRNG-dependent Track S statistical operations (permutation/bootstrap/scan p-values), capabilities and effects remain unsupported; deterministic `core.f64a.rank`, `core.f64a.corr.spearman`, `core.stats.scan.corr.r`/`scan.spearman.r`, `core.stats.fisher_exact`, `chi_square`, `p_adjust.bonferroni`/`bh`, `confirm.bh`, `split.discovery`/`holdout`, and bounded seeded `power.two_proportion`/`mde.two_proportion` (same default limits, 5,000,000-work-unit browser replay cap) are replayed. The i64/loop implementation is covered by differential tests for arithmetic/overflow, comparisons, casts, and loop receipts; browser arrays and the verifier/Python edge cases have focused regression tests. CI runs the full suite and interpreter/Python/WASM conformance on Python 3.10, 3.12, and 3.13, plus the browser verifier under Node.js 22. The WASM backend currently conforms on 99/143 corpus cases; 44 unsupported cases are explicitly skipped, not counted as passes. The per-commit f64 oracle matrix checks 140 Decimal-derived square-root vectors against `f64.sqrt`/`Math.sqrt` and 169 exact-rational input pairs (2,028 JavaScript checks) covering `add`/`sub`/`mul`/`div`, all six comparisons, `neg`, and `abs`, including signed zero, subnormals, overflow, and division by zero, on Ubuntu x64 and Ubuntu ARM64 with explicit runner-architecture assertions. macOS ARM64 runs the same checks in a separate scheduled/manual workflow (`.github/workflows/sqrt-macos.yml`) because hosted macOS runners can cancel queued jobs before they start. Each primary CI job also has an explicit timeout: 20 minutes for the Python test/conformance matrix, 10 minutes for each f64 oracle job, and 15 minutes for Pages deployment. "Verified" means reproducible, not authentic.

The [type and operation matrix](docs/TYPE-OPERATION-MATRIX.md) distinguishes the supported scalar `f64` subset, the browser `f64[]` subset (`len`, `get`, `dot`, `sum`, `mean`, `min`, `max`), and the deterministic and bounded seeded Track S statistics replayed by the browser (`f64a.rank`, `f64a.corr.spearman`, `scan.corr.r`/`scan.spearman.r`, `fisher_exact`, `chi_square`, `p_adjust.bonferroni`/`bh`, `confirm.bh`, `split.discovery`/`holdout`, `power.two_proportion`, `mde.two_proportion`) from the remaining array, other PRNG-dependent statistical, capability, and effect operations, which remain unsupported by the browser verifier. The [baseline audit](docs/AUDIT-BASELINE.md) records the long-JSON loader correction, the effect-order scalability fix (CI passed on all three Python versions), and the empty-correlation-scan allocation guard (CI passed on all three versions). The loop-budget restriction, nested-repeat work cap, and malformed graph-name correction are covered by regression tests in the full CI suite.

The earlier loopback HTTP bridge (`nova-serve`) has been removed; nothing needs a local server or token any more.

<div dir="rtl" lang="ar">

**متحقق المتصفح (بدون خادم)**

يتحقق `web/index.html` من الإيصالات محلياً داخل المتصفح. يدعم i32 وi64 وbool ومجموعة `f64` المفردة، إضافة إلى العمليات الأساسية على `f64[]`: `len` و`get` و`dot` و`sum` و`mean` و`min` و`max`، مع حد أقصى للمصفوفة قدره مليون عنصر. تظل بقية عمليات المصفوفات والإحصاءات الأخرى المعتمدة على PRNG (التبديل وbootstrap وقيم p للمسح) والصلاحيات والآثار غير مدعومة؛ ويعيد المتصفح تشغيل `f64a.rank` و`f64a.corr.spearman` و`scan.corr.r`/`scan.spearman.r` وfisher_exact وchi_square وp_adjust.bonferroni/bh وconfirm.bh وsplit.discovery/holdout والعمليتين المبذورتين ومحدودتي العمل `power.two_proportion` و`mde.two_proportion` (بالحدود الافتراضية نفسها، وبسقف إعادة تشغيل في المتصفح قدره 5,000,000 وحدة عمل). يستخدم BigInt لتنفيذ i64، ويقبل العددين الصحيحين ±2^53 بدقة في مواضع `f64`، لكنه يعرض أي عدد صحيح خارج هذا النطاق بوصفه «غير مدعوم» بدل تقريب قيمته. يجب أن تكون حالات وجسم الحلقة من الأنواع المفردة فقط؛ ويعيد المتحقق تشغيل الحلقات حتى 5 ملايين تقييم لعقد جسم الحلقة، وما زاد على ذلك يظهر «غير مدعوم». تتضمن التغييرات اختبارات تفاضلية لـi64 واختبارات لإيصالات الحلقات، وتُفحص عبر CI على إصدارات Python 3.10 و3.12 و3.13 مع متحقق المتصفح على Node.js 22. وتوجد مصفوفة مراجع `f64` في كل التزام تقارن 140 متجهًا بتّيًا مشتقًا من مرجع `Decimal` للجذر التربيعي مع `f64.sqrt`/`Math.sqrt`، و169 زوج مدخلات من مرجع كسري دقيق (2028 فحصًا في JavaScript) يغطي `add`/`sub`/`mul`/`div` والمقارنات الست و`neg` و`abs` بما يشمل الصفر بإشارتيه والأعداد تحت العادية والتجاوز والقسمة على صفر، على Ubuntu x64 وUbuntu ARM64 مع فحص معمارية كل مشغّل. أما macOS ARM64 فيجري الاختبارات نفسها في Workflow منفصل مجدول ويدوي (`.github/workflows/sqrt-macos.yml`) لأن مشغّلات macOS المستضافة قد تلغي المهام المنتظرة قبل بدئها. ولكل وظيفة أساسية في CI مهلة صريحة: 20 دقيقة لمصفوفة اختبارات ومطابقة Python، و10 دقائق لكل وظيفة oracle لـf64، و15 دقيقة لنشر Pages. «متحقَّق» تعني قابلية إعادة الإنتاج، لا صحة نسبة الإيصال إلى كاتبه. وقد أُزيل الجسر المحلي `nova-serve`. ويسجل [تقرير تدقيق الأساس](docs/AUDIT-BASELINE.md) تصحيح محمّل JSON الطويل، وإصلاح قابلية توسع ترتيب الآثار الذي اجتاز CI على الإصدارات الثلاثة، وحماية مسح الارتباط الفارغ التي اجتازت CI على الإصدارات الثلاثة. أما قيد ميزانية الحلقات وحد التكرارات الفارغة وإصلاح اسم الرسم المعطوب، فتغطيها اختبارات تراجعية ضمن مجموعة CI الكاملة.

</div>

## Validation and tests

The test suite covers arithmetic, dependency ordering, unknown operations, type mismatches, cycles, overflow, exact operation input names, unexpected attributes, integer constant ranges, duplicate graph names, and invalid JSON module roots.

The independent square-root oracle and exact-rational arithmetic oracle can also be checked against the JavaScript implementation (requires Python 3.10+ and Node.js 22):

~~~bash
python tests/generate_sqrt_oracle_vectors.py | node tests/js/test_sqrt_oracle.mjs
python tests/generate_f64_oracle_vectors.py | node tests/js/test_f64_oracle.mjs
~~~

The deterministic seeded mutation suites, repository-hygiene helper, and benchmark smoke test can be run directly:

~~~bash
python -m unittest discover -s tests -p "test_fuzz_deterministic.py" -v
python -m unittest discover -s tests -p "test_dependabot_hygiene.py" -v
python -m unittest discover -s tests -p "test_limits_bench.py" -v
~~~

Validation establishes conformance to implemented rules. It does not prove that a program achieves its real-world goal, is secure against every attack, or is free of bugs.

`tests/test_numeric_properties.py` contains deterministic seeded property laws for all 44 operations registered in `nova.numeric.NUM_OPS` (scalar `f64`, comparisons, arrays, rank/Spearman, permutation tests, effect sizes, bootstrap intervals, p-value adjustment, scans, confirmation, and splits). A coverage test fails if a registered numeric operation has no mapped property law. These are finite random samples and algebraic checks, not formal proofs or exhaustive validation.

<div dir="rtl" lang="ar">

يتضمن `tests/test_numeric_properties.py` قوانين خصائص مبذورة وحتمية لجميع العمليات الـ44 المسجلة في `nova.numeric.NUM_OPS` (القيم العددية `f64` والمقارنات والمصفوفات والرتب وسبيرمان واختبارات التبديل وحجم الأثر وفترات bootstrap وتصحيح قيم p والمسح والتأكيد والتقسيم). ويفشل اختبار التغطية إذا أضيفت عملية عددية مسجلة بلا قانون خاصية مرتبط بها. هذه عينات عشوائية محدودة وفحوص جبرية، وليست براهين رسمية أو تحققًا شاملًا.

تُشغَّل الاختبارات بالأمر `python -m unittest discover -s tests`. وتغطي المدقّق والمفسّر والـbackend والإيصالات والعقود والأعداد العلمية، إضافة إلى مجموعة المطابقة. يمكن أيضًا تشغيل مرجعي الجذر التربيعي والحساب الكسري الدقيق مقابل تنفيذ JavaScript بالأمرين أعلاه (يتطلبان Python 3.10+ وNode.js 22). كما يمكن تشغيل مجموعات الطفرات الحتمية ذات البذور الثابتة وأداة نظافة المستودع واختبار الدخان لقياس الأداء مباشرة بالأوامر أعلاه.

</div>

## Contract report and restricted static proofs

`python -m nova.contracts FILE [FILE ...]` reports each graph's `requires`/`ensures`, flags constant-only ensures, and runs a small sound static analysis for a documented restricted subset. For pure scalar `bool`/`i32` graphs whose contract nodes use constants, inputs, interval-safe checked arithmetic, comparisons, and boolean `and`/`or`/`not`/`select`, the analysis derives input bounds from direct input-versus-constant preconditions (including `and`/`or`/`not` combinations) and reports each ensure as `proven`, `disproven`, `unproved`, or `vacuous` when the preconditions are contradictory. Anything outside that subset — including overflow uncertainty, arrays, `f64`, `i64`, loops, regions, and effects — is reported `unproved`, never assumed. This is an incomplete abstract interpreter for a small fragment, not a general theorem prover, SMT solver, or proof checker; run-time `require`/`ensure` checks are unchanged. Separately, the experimental `src/nova/smt.py` helper accepts a bounded i32 expression subset, preserves zero-divisor definedness constraints, rejects `overflow_div` by zero, and emits line-delimited SMT-LIB text; it does not expand the static contract analyzer's proven subset. The browser/DOM boundary helper (`src/nova/web_boundary.py`) accepts only the three declared `nova_dom` import signatures (`get_text`, `set_text`, `dispatch_event`) with their exact parameter/result types and matching read/write/events capabilities; arbitrary module/name/signature combinations fail closed.

~~~bash
python -m nova.contracts examples/inputs.nova
~~~

<div dir="rtl" lang="ar">

**تقرير العقود والبراهين الساكنة المحدودة**

يعرض `python -m nova.contracts FILE [FILE ...]` عقود `requires`/`ensures` لكل رسم، ويشير إلى عقود `ensure` الثابتة فقط، ويشغّل تحليلًا ساكنًا سليمًا لمجموعة فرعية محدودة وموثقة. في الرسوم الخالصة ذات القيم `bool`/`i32` التي تستخدم فيها عقودها الثوابت والمدخلات والحساب المتحقق الآمن ضمن الفترات والمقارنات والعمليات المنطقية `and`/`or`/`not`/`select`، يستنتج التحليل حدود المدخلات من شروط مسبقة تقارن مدخلًا مباشرة بثابت (بما في ذلك تركيبات `and`/`or`/`not`)، ويصنّف كل `ensure` إلى `proven` أو `disproven` أو `unproved` أو `vacuous` عند تناقض الشروط المسبقة. كل ما يخرج عن هذه المجموعة — بما فيه احتمال تجاوز السعة أو المصفوفات أو `f64` أو `i64` أو الحلقات أو المناطق أو الآثار — يُصنّف `unproved` ولا يُفترض أبدًا. هذا مفسّر مجرّد غير مكتمل لجزء صغير، وليس مُثبتًا عامًا أو حلّال SMT أو مدقق براهين؛ وفحوص `require`/`ensure` أثناء التشغيل تبقى كما هي. وبصورة منفصلة، تقبل أداة `src/nova/smt.py` التجريبية مجموعة محدودة من تعبيرات i32، وتحافظ على شروط صلاحية القسمة ذات المقام غير الصفري، وترفض `overflow_div` عند القسمة على صفر، وتصدر نص SMT-LIB بأسطر فعلية؛ لكنها لا توسع مجموعة التحليل الساكن المثبتة. كما لا تقبل أداة حدود المتصفح/DOM (`src/nova/web_boundary.py`) إلا توقيعات الاستيراد الثلاثة المعلنة من `nova_dom` (`get_text` و`set_text` و`dispatch_event`) بأنواع المعاملات والنتائج وصلاحيات القراءة/الكتابة/الأحداث المحددة؛ وتُرفض التركيبات الاعتباطية للموديول والاسم والتوقيع.

</div>


### SMT and DOM boundary validation

PR #682 adds a finite 5-second Z3 timeout, constrains div/mod expressions to non-zero divisors, validates SMT-LIB export atoms, and allow-lists DOM capabilities plus import parameter/result types. Exact-head CI is pending. A timeout bounds solver work; it does not guarantee every query is decided.

## Untrusted-input fuzzing and repository hygiene

`tests/test_fuzz_deterministic.py` turns the earlier ad-hoc hostile-input checks into fixed-seed, fixed-count mutation suites for NOVA Text parsing (350 mutations), JSON module loading (250), structural validation (220), receipt verification (180), and the observation archive reader (250). `tests/test_browser_verifier.py` adds 250 seeded receipt mutations for the JavaScript verifier. Every mutation must either return a valid value or raise `NovaError`; receipt verification must return a problem list rather than crash. The minimized regression cases from prior audits remain in `tests/test_core.py`, `tests/test_loops.py`, `tests/test_limits.py`, `tests/test_text.py`, `tests/test_obs.py`, `tests/test_receipt.py`, and `tests/test_browser_verifier.py`. These seeded runs are finite evidence, not exhaustive proof; any new host-language exception or acceptance disagreement found later should be minimized into a committed regression case.

`tools/prune_superseded_dependabot.py`, run by `.github/workflows/prune-superseded-dependabot.yml` on a weekly schedule or manual dispatch (never on pushes or pull requests), closes open superseded Dependabot action PRs and deletes their obsolete branches when every action version added by the PR is already matched or exceeded by an action pin on the default branch. It only considers `dependabot[bot]` branches named `dependabot/github_actions/...` whose head belongs to this repository, skips merged PRs owned by the merged-branch pruning workflow, and supports `--dry-run`. A local dry run identified four closed stale action branches (PRs #64–#67, including `dependabot/github_actions/actions/setup-node-7`) as safe to delete. A manual dispatch of the workflow ([run 51415038991](https://github.com/md1god/NOVA/actions/runs/51415038991)) completed successfully and removed all four obsolete branches; the repository branch list then contained only `main`.


### File capability scope hardening

PR #687 makes the original `File.Read` scope path undergo component-by-component no-follow inspection before canonicalization and rejects hard-linked targets as well as non-regular files. Descriptor-relative opening remains the read boundary; exact-head CI is pending.

## Performance and memory at documented limits

`benchmarks/limits_bench.py` measures reproducible wall-clock time and `tracemalloc` peak Python allocation for NOVA Text parsing (100,000 nodes), validation (250,000 nodes total), per-graph and total over-limit rejection (100,001 and 250,001 nodes), reference-interpreter execution of a 100,000-node graph under matching `Budget(100000,100000,100000)`, and `core.f64a.sum` over 1,000,000 `f64` elements. The checked-in run ([`benchmarks/results-limits-2026-12-23.json`](benchmarks/results-limits-2026-12-23.json), documented in [`benchmarks/LIMITS.md`](benchmarks/LIMITS.md)) was recorded on CPython 3.13.7, Windows 10 x64, 4 logical CPUs: parsing about 0.44 s (about 96 MB traced peak), validating 250,000 nodes about 2.39 s (about 76 MB), rejecting a 100,001-node graph about 0.014 ms, rejecting 250,001 total nodes about 1.93 s, interpreting 100,000 nodes about 1.29 s, and summing 1,000,000 `f64` elements about 0.94 s. These are single-machine sampled measurements, not a universal performance claim; `Budget` remains a fail-closed execution guardrail, not a wall-clock limit or sandbox. The harness exposes a future optimization target: the total-node limit is checked incrementally, so an over-total module still validates earlier 100,000-node graphs first.

<div dir="rtl" lang="ar">

**تلعيب مدخلات غير موثوقة ونظافة المستودع**

يحوّل `tests/test_fuzz_deterministic.py` فحوص المدخلات العدائية المؤقتة السابقة إلى مجموعات طفرات حتمية ببذور وعدد تكرارات ثابتين: تحليل NOVA Text (350 طفرة)، وتحميل وحدات JSON (250)، والتحقق البنيوي (220)، والتحقق من الإيصالات (180)، وقارئ أرشيف الملاحظات (250). ويضيف `tests/test_browser_verifier.py` 250 طفرة إيصال مبذورة لمتحقق JavaScript. يجب أن تعيد كل طفرة قيمة صالحة أو ترفع `NovaError`، ويجب أن يعيد التحقق من الإيصال قائمة مشكلات بدل الانهيار. وتبقى حالات الانحدار المصغّرة من التدقيقات السابقة في `tests/test_core.py` و`tests/test_loops.py` و`tests/test_limits.py` و`tests/test_text.py` و`tests/test_obs.py` و`tests/test_receipt.py` و`tests/test_browser_verifier.py`. هذه التشغيلات المبذورة أدلة محدودة وليست برهانًا شاملًا؛ وأي استثناء جديد من لغة المضيف أو اختلاف قبول مستقبلي ينبغي تصغيره إلى حالة انحدار ملتزمة.

يشغّل `.github/workflows/prune-superseded-dependabot.yml` الأداة `tools/prune_superseded_dependabot.py` وفق جدول أسبوعي أو يدويًا فقط (وليس عند الدفع أو طلبات الدمج)؛ فتغلق طلبات Dependabot المفتوحة المتجاوزة لإجراءات GitHub Actions وتحذف فروعها القديمة عندما يكون كل إصدار إجراء أضافه الطلب مساويًا أو أقل من تثبيت موجود على الفرع الافتراضي. لا تعتبر الأداة إلا فروع `dependabot[bot]` الواقعة تحت `dependabot/github_actions/...` والتابعة لمستودع الرأس نفسه، وتتجاوز طلبات الدمج المدمجة التي يعالجها Workflow تقليم الفروع المدمجة، وتدعم `--dry-run`. حدد تشغيل تجريبي محلي أربعة فروع إجراءات قديمة مغلقة (الطلبات #64–#67 ومنها `dependabot/github_actions/actions/setup-node-7`) كآمنة للحذف. ثم أكمل التشغيل اليدوي للـWorkflow ([51415038991](https://github.com/md1god/NOVA/actions/runs/51415038991)) بنجاح وحذف الفروع القديمة الأربعة؛ وبعدها لم تكن قائمة فروع المستودع تضم سوى `main`.

**الأداء والذاكرة عند الحدود الموثقة**

يقيس `benchmarks/limits_bench.py` الزمن القابل لإعادة القياس وذروة تخصيص Python عبر `tracemalloc` لتحليل NOVA Text (100,000 عقدة)، والتحقق (250,000 عقدة إجمالًا)، ورفض التجاوز لكل رسم وللمجموع (100,001 و250,001 عقدة)، وتشغيل المفسّر المرجعي لرسم من 100,000 عقدة بميزانية مطابقة `Budget(100000,100000,100000)`، و`core.f64a.sum` على 1,000,000 عنصر `f64`. سُجّل التشغيل المحفوظ ([`benchmarks/results-limits-2026-12-23.json`](benchmarks/results-limits-2026-12-23.json)، الموثق في [`benchmarks/LIMITS.md`](benchmarks/LIMITS.md)) على CPython 3.13.7 وWindows 10 x64 بأربع وحدات معالجة منطقية: التحليل نحو 0.44 ثانية (ذروة متتبعة نحو 96 ميغابايت)، والتحقق من 250,000 عقدة نحو 2.39 ثانية (نحو 76 ميغابايت)، ورفض رسم من 100,001 عقدة نحو 0.014 مللي ثانية، ورفض 250,001 عقدة إجمالًا نحو 1.93 ثانية، وتشغيل 100,000 عقدة نحو 1.29 ثانية، وجمع 1,000,000 عنصر `f64` نحو 0.94 ثانية. هذه قياسات معاينة على جهاز واحد وليست ادعاء أداء شاملًا؛ وتبقى `Budget` حاجزًا فاشل الإغلاق للتنفيذ لا حدًا زمنيًا ولا صندوق رمل. وتكشف الأداة هدف تحسين مستقبليًا: يُفحص حد إجمالي العقد تدريجيًا، لذا يتحقق المدقق أولًا من الرسوم السابقة ذات 100,000 عقدة قبل رفض وحدة تتجاوز الإجمالي.

</div>

## Resource limits

`validate_module`, `execute_module`, and `compile_graph` enforce `nova.Limits` before any expensive work: at most 64 graphs, 100,000 nodes per graph, 250,000 nodes in total, 256-character identifiers, and 64 capabilities per graph (override by passing your own `Limits`). The CLI and parser report an oversized integer literal as a normal error. These limits bound validation cost for hostile input; they are not a CPU-time or memory sandbox for execution.

**Execution budget.** Separately from validation `Limits`, the reference interpreter accepts a `Budget` (`max_steps` for executed nodes, `max_work` for estimated work units: one per node, plus array elements, plus permutations × sample size). Exceeding it aborts the run with an error; no partial result is reported. CLI: `--max-steps N`, `--max-work N` (interpreter only; the Python backend and browser verifier do not enforce it; the browser separately caps loop replay at 5,000,000 body-node evaluations; `max_cells` bounds the memory held by node results, counted as one cell per scalar and per array element; CLI `--max-cells N`). Inside `core.loop.fold`, each body iteration is limited by the remaining cells, and body results do not accumulate across iterations.

<div dir="rtl" lang="ar">

**حدود الموارد**

تفرض `validate_module` و`execute_module` و`compile_graph` الكائن `nova.Limits` قبل أي عمل مكلف: 64 رسمًا كحد أقصى، و100,000 عقدة لكل رسم، و250,000 عقدة إجمالًا، ومعرّفات بطول 256 حرفًا، و64 صلاحية لكل رسم (يمكن تمرير `Limits` خاص). ويُبلغ الـCLI والمحلّل عن العدد الصحيح الضخم كخطأ عادي. هذه الحدود تقيّد كلفة التحقق من مدخلات عدائية، وليست sandbox لوقت المعالج أو الذاكرة أثناء التنفيذ.

وإضافةً إلى ذلك توجد **ميزانية تنفيذ** منفصلة (`Budget`): حدّ لعدد العقد المنفَّذة وحدّ لوحدات عمل تقديرية (عقدة = وحدة، وعناصر المصفوفات، وعدد التبديلات × حجم العيّنة). عند تجاوزها يتوقف التشغيل بخطأ ولا تُعرض نتيجة. تُفعَّل بـ`--max-steps` و`--max-work`، وهي للمفسّر المرجعي فقط (الـbackend ومتحقق المتصفح لا يطبّقانها). وتوجد أيضًا ميزانية للذاكرة `max_cells` (`--max-cells N`): خلية لكل عدد مفرد ولكل عنصر مصفوفة، مجموعها على مدى التشغيل (المفسّر يحتفظ بكل النتائج حتى النهاية فالمجموع هو الذروة). وداخل `core.loop.fold` يتقيد كل دوران بالخلايا المتبقية، ولا تتراكم نتائج جسم الحلقة بين الدورات. عدد مجرّد لا بايتات.

</div>


### Shared JSON preflight limits

PR #681 extends the shared JSON preflight with a 128-level nesting ceiling and a 16 MiB text-size ceiling, alongside the existing token ceiling. The checks run before `json.loads`; exact-head CI is pending.

## Experimental Python backend

`nova examples/add.nova --backend python` runs the same graph through generated Python; `--emit-python` prints the generated source. It exists to prove that a second implementation can pass the conformance suite and agree with the reference interpreter on 400 seeded random graphs (including overflow errors). It is **not** a native backend, makes no performance claim, and is not a sandbox: the generated code is built only from validated graphs and executed without builtins, but that is defence in depth, not a security boundary. The backend currently supports the graph, capability, input, and validation-limit arguments; optional interpreter node tracing and execution `Budget` controls are not implemented. A regression test also checks that `require` predicates depending on effectful trace results are enforced by both implementations. Within a single `compile_graph` call, conditional-region and loop-body graphs now share one validated dependency-order map and one compiled-graph cache, so nested subgraphs are not revalidated or recompiled repeatedly. The regression test asserts one module-validation call and the expected loop result; this is a targeted reuse improvement, not a broad benchmark claim.

<div dir="rtl" lang="ar">

**backend تجريبي بلغة Python**

الأمر `nova examples/add.nova --backend python` ينفّذ الرسم نفسه عبر شيفرة Python مولّدة، و`--emit-python` يطبع الشيفرة المولّدة. الهدف إثبات أن تنفيذًا ثانيًا يمرّ بمجموعة المطابقة ويتفق مع المفسّر المرجعي على 400 رسم عشوائي ثابت البذرة (بما فيها أخطاء overflow). هذا **ليس** backend أصليًا، ولا يدّعي أي أداء، وليس sandbox: الشيفرة المولّدة تُبنى من رسوم تم التحقق منها فقط وتُنفّذ بلا builtins، لكن ذلك دفاع إضافي وليس حدًا أمنيًا. يدعم الـbackend حاليًا معاملات الرسم والصلاحيات والمدخلات وحدود التحقق، لكنه لا ينفّذ تتبّع العقد الاختياري أو ميزانية التنفيذ `Budget` الخاصة بالمفسّر. ويختبر انحدار إضافي أن شروط `require` المعتمدة على نتائج عمليات `trace` ذات الأثر تُفحص في التنفيذين. وضمن استدعاء واحد لـ`compile_graph`، تشترك رسوم المناطق الشرطية وأجسام الحلقات في خريطة ترتيب الاعتماديات المتحقق منها وفي مخبأ واحد للرسوم المترجمة، لتجنب تكرار التحقق والترجمة للرسوم الفرعية. يثبت اختبار الانحدار مرور تحقق الوحدة مرة واحدة والنتيجة المتوقعة للحلقة؛ وهذا تحسين محدد لإعادة الاستخدام وليس ادعاءً عامًا للأداء.

</div>


### Loop-body compile cache

PR #680 passes the parent validation order and compiled-graph cache into loop-body compilation, matching the conditional-region path. A regression test asserts one module validation per top-level compile. Exact-head CI is pending; runtime loop semantics are unchanged.

## Benchmarks

- U17-1 hardware workload analysis: `benchmarks/hardware-workloads/` contains a deterministic static analysis over 28 real repository workloads (manifest + report). It ranks stable hot ops by cross-workload prevalence (not fabricated wall-clock numbers); runtime hardware profiling remains follow-up work.


`python benchmarks/bench.py` compares the interpreter, the Python backend, and hand-written Python on synthetic graphs, with warm-up, repeated samples, and environment disclosure. One sandbox run is recorded in [benchmarks/RESULTS.md](benchmarks/RESULTS.md) with its caveats. These are not native-code measurements and show no advantage over native toolchains. `benchmarks/limits_bench.py` adds reproducible timing and traced-allocation measurements at the documented validation and execution limits; its recorded run is in [benchmarks/LIMITS.md](benchmarks/LIMITS.md).

<div dir="rtl" lang="ar">

**القياسات**

يقارن `python benchmarks/bench.py` بين المفسّر وbackend الـPython وشيفرة Python مكتوبة يدويًا على رسوم اصطناعية، مع تسخين وعينات متكررة وإفصاح عن البيئة. سُجّل تشغيل واحد في بيئة معزولة (sandbox) في [benchmarks/RESULTS.md](benchmarks/RESULTS.md) مع تحفظاته. هذه ليست قياسات لشيفرة أصلية ولا تُظهر أي أفضلية على سلاسل الأدوات الأصلية. ويضيف `benchmarks/limits_bench.py` قياسات زمن وذاكرة متتبعة قابلة لإعادة الإنتاج عند حدود التحقق والتنفيذ الموثقة؛ والتشغيل المسجل في [benchmarks/LIMITS.md](benchmarks/LIMITS.md).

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

NOVA has `f64` and `f64[]` (IEEE binary64, finite values only: NaN, infinity, division by zero and negative square roots are errors), and operations for statistics: sums with `math.fsum`, mean, variance, Pearson and Spearman (rank) correlation, Cohen's d, seeded permutation tests, percentile bootstrap intervals, Bonferroni and Benjamini–Hochberg adjustment. Pearson correlation keeps its ordinary centered arithmetic when intermediates are safe and falls back to independently scaling each input when squared sums or their denominator would overflow or underflow. Cohen's d keeps the ordinary pooled-variance calculation for normal inputs and uses a scaled weighted calculation if an intermediate sum would overflow despite finite sample variances. Randomness is a fixed SplitMix64 stream, so a seed gives the same answer on every backend.

For exploratory work the protocol is part of the language rather than an outside script: `core.stats.split.discovery` and `core.stats.split.holdout` partition data by seed (equal-length arrays are split alike), and `core.stats.confirm.bh` selects candidates on the discovery half (Benjamini–Hochberg) and confirms them on the holdout half (Bonferroni over the selection, same effect sign). `core.stats.scan.corr.r` and `core.stats.scan.corr.p` test a whole family of candidate columns against a target in one operation (the column count is an explicit argument, and column `j` uses seed `seed + j`). A graph can declare `adjusted_only`: the validator then rejects any output that depends on an unadjusted p-value (a static check; it does not prove the family was complete or the question sound). One program and one receipt hold the whole search and its confirmation.

What this does **not** do: it does not make a hypothesis true, it does not choose the right test, and it cannot detect a flawed question. A reproduced result is not a correct result. The worked experiments in `examples/experiments/` report what was and was not established; the ledger is [FINDINGS.md](FINDINGS.md).

<div dir="rtl" lang="ar">

**الأعداد العلمية والاكتشاف (المسار S)**

في NOVA نوعان `f64` و`f64[]` (IEEE binary64 بقيم منتهية فقط: NaN واللانهاية والقسمة على صفر والجذر التربيعي لعدد سالب كلها أخطاء)، وعمليات إحصائية: مجاميع بـ`math.fsum`، والمتوسط والتباين وارتباطا بيرسون وسبيرمان (الرتب) وCohen's d، واختبارات التبديل ذات البذرة، وفترات bootstrap المئوية، وتصحيحا Bonferroni وBenjamini–Hochberg. يحافظ ارتباط بيرسون على حسابه المتمركز المعتاد ما دامت القيم الوسيطة آمنة، ويلجأ إلى تحجيم مستقل لكل مدخل إذا كانت مجاميع المربعات أو مقام الارتباط ستفيض أو تنخفض عدديًا إلى الصفر. ويحافظ حساب Cohen's d على الصيغة المعتادة للتباين المجمّع في الحالات العادية، ويستخدم حسابًا موزونًا مُقاسًا إذا كان الجمع الوسيط سيفيض رغم أن تبايني العينتين منتهيان. العشوائية تيار SplitMix64 ثابت، فالبذرة نفسها تعطي النتيجة نفسها في كل backend.

بروتوكول الاستكشاف جزء من اللغة لا سكريبت خارجي: العمليتان `core.stats.split.discovery` و`core.stats.split.holdout` تقسّمان البيانات بالبذرة (المصفوفات المتساوية الطول تُقسَّم بالطريقة نفسها)، والعملية `core.stats.confirm.bh` تختار المرشّحين على نصف الاكتشاف (Benjamini–Hochberg) وتؤكدهم على نصف التحقق (Bonferroni على المختارين مع اتفاق إشارة الأثر). والعمليتان `core.stats.scan.corr.r` و`core.stats.scan.corr.p` تختبران عائلة كاملة من الأعمدة المرشَّحة أمام هدف في عملية واحدة (عدد الأعمدة وسيط صريح، والعمود `j` يستعمل البذرة `seed + j`). ويمكن للرسم أن يعلن `adjusted_only` فيرفض المدقّق أي مخرج يعتمد على قيمة p غير مصحَّحة (فحص ساكن؛ لا يثبت اكتمال العائلة ولا سلامة السؤال)، فيظهر حجم العائلة في الرسم وبصمته وفي طول النتيجة. برنامج واحد وإيصال واحد يضمّان البحث والتأكيد معًا.

ما **لا** تفعله: لا تجعل الفرضية صحيحة، ولا تختار الاختبار المناسب، ولا تكشف سؤالًا معيبًا. النتيجة المعادة ليست بالضرورة نتيجة صحيحة. التجارب في `examples/experiments/` تذكر ما ثبت وما لم يثبت، وسجل النتائج في [FINDINGS.md](FINDINGS.md).

</div>

## Autopilot: unattended roadmap tasks

`tools/autopilot.py` runs the tasks in `tools/autopilot_tasks.json` with OpenCode from `.github/workflows/autopilot.yml`, every hour or on demand. A change reaches `main` only if it stays inside its task's files, adds a test for every code change or code task, removes no tests or assertions, passes the unit tests and conformance suites, is approved by a model other than its author, and passes the full CI on its branch. These gates reduce errors; they do not prove there are none. Each run first asks every model to create one small file and drops the models that cannot, printing why. Isolated GitHub Actions workers use a read-only shared copy of the runner's Rust executable shims and installed rustup toolchains, so task UIDs do not need access to the runner's private home. Each task keeps its own `HOME`, `CARGO_HOME`, and writable `RUSTUP_HOME`. Its private rustup home holds update hashes, downloads, and temporary state, while its `toolchains` entry points to the shared read-only installed toolchains. Host Cargo configuration, registry caches, and credentials are not shared. Model discovery accepts only provider model IDs explicitly marked free; Codex CLI models are enabled only through the existing ChatGPT-plan authentication, and unmarked/metered API model IDs are rejected even when configured through `AUTOPILOT_MODELS`. The Autopilot dispatch preflight runs its unit suite as an isolated UID; its environment-sensitive tests explicitly mock host Rust-toolchain staging and use a read-only, exact-path Git safe-directory check.

Provider credentials may be supplied as repository secrets for authentication, but the scheduler selects only model IDs explicitly marked free (`:free` or `opencode/...-free`); unmarked or metered API models are rejected even when listed in `AUTOPILOT_MODELS`. Codex CLI models are enabled only through the existing ChatGPT-plan auth file. Free provider endpoints can still have rate limits or availability constraints. To stop the automation, disable the "NOVA autopilot" workflow in the Actions tab.

<div dir="rtl" lang="ar">

يشغّل `tools/autopilot.py` مهام `tools/autopilot_tasks.json` عبر OpenCode من `.github/workflows/autopilot.yml` كل ساعة أو يدويًا. لا يصل أي تغيير إلى `main` إلا إذا بقي داخل ملفات مهمته، وأضاف اختبارًا لكل تغيير في الكود أو مهمة برمجية، ولم يحذف اختبارات أو تأكيدات، ونجح في الاختبارات ومجموعة المطابقة، ووافقت عليه نماذج المراجعة، ونجح في CI الكامل على فرعه. هذه البوابات تقلل الأخطاء ولا تثبت انعدامها. يطلب كل تشغيل أولًا من كل نموذج إنشاء ملف صغير، ويستبعد ما لا يستطيع ويطبع السبب. ويستخدم كل عامل معزول في GitHub Actions نسخة مشتركة للقراءة فقط من أدوات Rust التنفيذية وسلاسل الأدوات المثبتة، بدلًا من الوصول إلى مجلد المستخدم المضيف الخاص. ويظل `HOME` و`CARGO_HOME` و`RUSTUP_HOME` منفصلة وقابلة للكتابة لكل مهمة. يحتفظ مجلد rustup الخاص بكل مهمة ببصمات التحديث والتنزيلات والحالة المؤقتة، بينما يشير مجلد `toolchains` فيه إلى سلاسل الأدوات المثبتة المشتركة للقراءة فقط. ولا تُشارك إعدادات Cargo أو مخازن الحزم أو بيانات الاعتماد من المستخدم المضيف. ويقتصر اكتشاف النماذج على معرّفات مزودي الخدمة الموسومة صراحةً بأنها مجانية؛ ولا تُفعّل نماذج Codex CLI إلا باعتماد اشتراك ChatGPT الموجود، كما تُرفض معرّفات API غير الموسومة كمجانية حتى عند تحديدها في `AUTOPILOT_MODELS`. ويشغّل فحص Autopilot التمهيدي اختبارات الوحدة بهوية معزولة؛ لذلك تحاكي اختبارات البيئة تجهيز أدوات Rust الخاصة بالمضيف، وتستخدم فحص Git للقراءة فقط مع اعتماد المسار المحدد وحده.

يمكن توفير بيانات اعتماد مزودي النماذج كأسرار في المستودع للمصادقة، لكن المجدول لا يختار إلا معرّفات النماذج الموسومة صراحةً بأنها مجانية (`:free` أو `opencode/...-free`)، ويرفض نماذج API غير الموسومة أو المدفوعة حتى عند إدراجها في `AUTOPILOT_MODELS`. ولا تُفعّل نماذج Codex CLI إلا عبر ملف اعتماد اشتراك ChatGPT الموجود. وقد تظل نقاط الوصول المجانية خاضعة لحدود الاستخدام أو التوفر. لإيقاف الأتمتة عطّل الـworkflow المسمى "NOVA autopilot" من تبويب Actions.

</div>

## Roadmap

The **canonical strategic roadmap** is [NOVA Universal Language & Machine Architecture Roadmap](docs/ROADMAP-UNIVERSAL.md), with a [complete Arabic edition](docs/ROADMAP-UNIVERSAL.ar.md). It expands NOVA from its experimental v0.1 base toward a general-purpose programming language, portable semantic Core, compiler/runtime, standard library, package ecosystem, SDK/IDE, web/desktop/mobile/game/scientific/embedded/OS targets, independent verification, and an open AI-agent interoperability protocol.

This is a destination and staged engineering plan—not a statement that future capabilities already exist. The current source code, tests, [support matrix](docs/support-matrix.md), and [FINDINGS.md](FINDINGS.md) remain authoritative for implementation status. Stage 0 evidence and follow-up verification are tracked in the [baseline audit](docs/AUDIT-BASELINE.md), alongside the [threat model](docs/THREAT_MODEL.md), [decision register](docs/DECISION_REGISTER.md), and [language/compiler research matrix](docs/LANGUAGE-RESEARCH-MATRIX.md). The threat model records interpreter-only execution budgets and the browser verifier's scalar-`f64` and basic `f64[]` subsets; it does not claim runtime isolation or a universal float proof. At the 2026-12-23 audit baseline, the recursive Git tree at `c902352` contained 330 tracked files (352 entries: 330 files and 22 directories), while content-level review remained partial. The latest fully green per-commit `main` code/test baseline recorded then was commit `90fddd7` ([run 51674153870](https://github.com/md1god/NOVA/actions/runs/51674153870)); the later `c902352` commit was documentation-only and excluded from code/test CI by the workflow's Markdown path filters. The separate security/quality audit [run 51674154474](https://github.com/md1god/NOVA/actions/runs/51674154474) passed.

### Strategic direction

NOVA has two coordinated identities:

- **NOVA Language:** a human-usable general-purpose language for building software.
- **NOVA Core Architecture:** the versioned, typed semantic representation that connects source languages, AI agents, runtimes, compilers, and hardware backends.

The aim is an open, provider-neutral machine-oriented language and protocol that humans and independent agents can author, inspect, validate, execute, optimize, and verify. NOVA does not replace processor instruction sets; backends lower its semantics to existing hardware.

### Roadmap principles

- Preserve the current implementation; no unjustified rewrite.
- One semantic Core is the source of truth for all authoring surfaces and backends.
- A backend must preserve semantics or explicitly report unsupported operations.
- No feature is complete without code, tests, evidence, documentation, and acceptance criteria.
- Execution, reproducibility, contract checking, replication, and formal proof are distinct trust levels.
- Security requires enforceable isolation, not merely a validator or interpreter.
- Performance and safety claims require reproducible independent evidence.
- AI-generated changes pass the same tests, security checks, and review gates as human changes.
- English and Arabic project documentation stay synchronized.

### Destination stages

| Stage | Destination |
|---|---|
| 0 | Baseline audit, charter, governance, and decision register |
| 1 | Stable Core semantics, canonical encoding, and conformance |
| 2 | General-purpose NOVA language and compiler front end |
| 3 | Memory, ownership, effects, errors, resource model, and runtime safety |
| 4 | Native compiler and executable programs |
| 5 | Standard library, package manager, and registry |
| 6 | C/Rust/C++/Python/JavaScript interoperability |
| 7 | WebAssembly, browser, web services, and full-stack development |
| 8 | NOVA Studio, IDE, debugger, profiler, and developer tools |
| 9 | Desktop and mobile applications |
| 10 | Graphics, GPU, game-development libraries, and complete games |
| 11 | Scientific computing, discovery, replication, and evidence workflows |
| 12 | Independent proof checker, formal verification, and security assurance |
| 13 | Concurrency, parallel scheduling, GPU, and heterogeneous compute |
| 14 | Universal Agent Protocol and multi-provider AI development |
| 15 | Self-hosting compiler and reproducible bootstrap |
| 16 | Embedded systems and operating-system research |
| 17 | Conditional hardware and accelerator research |
| 18 | Open standard, independent implementations, and ecosystem governance |

Each stage has detailed work items and exit criteria in the [full roadmap](docs/ROADMAP-UNIVERSAL.md). Stages are dependency ordered; later product tracks cannot be called complete before their prerequisites pass.

### Existing technical tracks

The earlier implementation notes for the current v0.1 subset and scientific Track S remain available in [docs/roadmap.md](docs/roadmap.md). Where that historical plan conflicts with the universal roadmap, the universal roadmap is the strategic authority; source code and tests remain the authority for what is implemented.

### Roadmap log
- 2027-01-01: Audit + honesty update: 74 complete records audited per element (69 kept complete, 5 reverted to partial: U5-4, U6-2, U6-4, U11-4, DOCS); records now show 69 complete / 40 partial / 19 not started of 128. See `docs/audit/complete-records.md` (PR #661).
- 2027-01-01: تحديث التدقيق والصدق: دُقّقت 74 سجلاً مكتملاً عنصراً بعنصر (أُبقي 69 مكتملاً وأُعيد 5 إلى جزئي: U5-4 وU6-2 وU6-4 وU11-4 وDOCS)؛ صارت السجلات 69 مكتملاً / 40 جزئياً / 19 غير مبتدأ من أصل 128. راجع `docs/audit/complete-records.md` (PR #661).
- 2026-12-31: U2-7 follow-up: the compiled Python backend now enforces refined inputs identically to the interpreter (same `nova.validation.invalid_input` error) instead of rejecting them; WASM and native still reject explicitly.
- 2026-12-31: متابعة U2-7: منفذ Python المترجم صار يطبّق المدخلات المقيدة مثل المفسر تمامًا (نفس الخطأ `nova.validation.invalid_input`) بدل رفضها؛ وWASM وnative ما زالا يرفضان صراحة.
- 2026-12-31: U2-7 slice (partial): NOVA Text `input month: i32 in 1..12 as Month` (and `const 5 in 1..12 as Month`) lowers to a closed node attribute; the validator rejects bad declarations and out-of-range constants, the interpreter rejects out-of-range inputs with `nova.validation.invalid_input`; Python/WASM/native raise explicit unsupported errors and the browser verifier fails closed. `spec/` untouched.
- 2026-12-31: شريحة U2-7 (جزئية): صياغة NOVA Text `input month: i32 in 1..12 as Month` (و`const 5 in 1..12 as Month`) تتحول إلى سمة عقدة مغلقة؛ المدقق يرفض التصريحات الخاطئة والثوابت خارج المجال، والمفسر يرفض المدخلات خارج المجال بالخطأ `nova.validation.invalid_input`؛ ومنافذ Python/WASM/native ترفض صراحة والمدقق في المتصفح يفشل بأمان. لم يُعدَّل `spec/`.
- 2026-12-31: U2-7 closed: a refinement name has one definition per module and `"refinement": null` is rejected. Limits: i32/i64/u64 only, reference interpreter only.
- 2026-12-31: أُغلقت U2-7: اسم النوع المقيد له تعريف واحد داخل الوحدة، و`"refinement": null` مرفوض. الحدود: i32/i64/u64 فقط وعلى المفسر المرجعي فقط.
- 2026-12-31: S2-1 closed: `nova.resource_scope.ResourceScope`, release of values after failed runs, `effects_performed` on errors and `atomic_write`. No arena allocator or frozen lifecycle contract.
- 2026-12-31: أُغلقت S2-1: نطاق موارد وتحرير القيم بعد الفشل وتقرير الآثار المنفذة وكتابة ذرّية. لا يوجد arena allocator ولا عقد مجمّد.
- 2026-12-31: X-3 closed: tensor reshape/shape/flatten/index and stream window mean/sum are Core operations (interpreter and Python only).
- 2026-12-31: أُغلقت X-3: عمليات tensor ونوافذ stream صارت عمليات Core على المفسّر وPython فقط.
- 2026-12-30: U3-7 slice (partial): `src/nova/services.py` binds a named, recorded provider to each capability a graph needs (`RecordingTrace`, `FixtureFiles`); a run happens only if every need has a provider with the right authority and none is unused, and returns provider records plus a digest for replay. Not yet in receipts, no NOVA Text syntax, and no clock/random provider because NOVA has no such operation yet.
- 2026-12-30: شريحة U3-7 (جزئية): `src/nova/services.py` يربط مزوّدًا مسمّى ومسجَّلًا بكل صلاحية يحتاجها الرسم (`RecordingTrace` و`FixtureFiles`)؛ لا يعمل التشغيل إلا إذا وُجد لكل حاجة مزوّد بالصلاحية الصحيحة ولا مزوّد زائد، ويعيد سجلات المزوّدين وبصمتها لإعادة التشغيل. لم يُكتب في الإيصالات بعد، ولا صياغة في NOVA Text، ولا مزوّد ساعة/عشوائية لأن NOVA لا تملك هذه العمليات بعد.
- 2026-12-30: U8-6 slice (partial): `python -m nova.incremental validate` caches validation results by SHA-256 of the file bytes, options and all `src/nova/*.py`; failures stay failures, damaged entries are misses, `--full` forces a re-run and `--audit N` re-runs a seeded sample of hits and fails on any difference. Only `validate` is wired in; the stamp ignores the Node verifier, WASM runtime and OS. A hit is evidence, not proof.
- 2026-12-30: شريحة U8-6 (جزئية): الأمر `python -m nova.incremental validate` يخزّن نتائج التحقق بحسب SHA-256 لبايتات الملف والخيارات وكل ملفات `src/nova/*.py`؛ الفشل يبقى فشلًا، والمدخل التالف يُعدّ غيابًا، و`--full` يفرض إعادة التشغيل و`--audit N` يعيد تشغيل عيّنة ثابتة البذرة من الإصابات ويفشل عند أي اختلاف. المربوط `validate` فقط، والبصمة لا تشمل المتحقق Node ولا WASM ولا النظام. الإصابة دليل لا برهان.
- 2026-12-29: Studied the Blood language (README v0.0.19, read directly) and recorded NOVA design influences in `docs/design-influences.md`. Three roadmap/autopilot items were added: U2-7 refinement value types, U3-7 deterministic service effects, and U8-6 incremental verification. U2-7 now has a partial host-side bounded-integer implementation; U3-7 and U8-6 remain queued. The `where` refinement syntax is still only attributed to a video summary, not verified from Blood's README; Blood speed figures remain author-reported.
- 2026-12-29: دُرست لغة Blood (README الإصدار v0.0.19 قُرئ مباشرة) وسُجلت التأثيرات التصميمية في `docs/design-influences.md`. أُضيفت البنود U2-7 وU3-7 وU8-6؛ وأصبح U2-7 منفذًا جزئيًا كأنواع أعداد صحيحة محدودة على جانب المضيف، بينما U3-7 وU8-6 ما زالا في الطابور. صيغة `where` ما زالت منسوبة إلى ملخص فيديو فقط ولم تُتحقق من README الخاص بـBlood، وأرقام السرعة تظل ادعاءات المؤلفين.
- 2026-12-28: U1-4 wiring/coverage slice (partial): wired `shrink_op_and_inputs` into bool differential mismatch path (evidence), added bool not/and/or full-domain+seeded differential coverage, and added malformed graph-node/output families. PR #322 merged (squash) `791e21e4ae4ff9b6b0b61fd14de80dc71fbacc71`, mergedAt 2026-12-28T18:52:32Z; checks green. U1-4 remains partial.
- 2026-12-28: شريحة U1-4 (ربط/تغطية): رُبط shrinking بمسار mismatch لـ bool + تغطية bool تفاضلية + عائلات malformed لعُقد/مخرجات الرسم. جزئي.
- 2026-12-28: U1-4 structure/op shrinking + malformed-input families slice (partial): added deterministic `shrink_op_and_inputs` (evidence test) and new malformed-input families (invalid UTF-8 file, truncated .nova, wrong-structure validation, deep-nesting no-crash/validation reject). PR #319 merged (squash) `1b6ebc2dddf869c9450a3dd14c4c22d94972e341`, mergedAt 2026-12-28T18:08:18Z; checks green. U1-4 remains partial.
- 2026-12-28: شريحة U1-4 (shrinking للبنية/op + عائلات malformed): helper حتمي + اختبار evidence + عائلات malformed-input إضافية. U1-4 ما زال جزئيًا.
- 2026-12-28: U1-4 shrinking/coverage slice 2: deepened list-input shrinking + harness evidence test; added i32 `neg`/`abs`/`mod.checked` boundary+seeded differential cases with shrinking. PR #316 merged (squash) `5957f6668694d2151300cbaff689d73cf8a2aa6e`, mergedAt 2026-12-28T17:40:29Z; checks green. U1-4 remains partial.
- 2026-12-28: شريحة U1-4 (2): تعميق shrinking لمدخلات list + تغطية تفاضلية لـ i32 neg/abs/mod.checked (حدود+seeded). U1-4 ما زال جزئيًا.
- 2026-12-28: U1-4 shrinking slice: added deterministic input shrinking helper (`shrink_input_dict`) wired into differential mismatch reporting + harness evidence test (not proof). PR #312 merged (squash) `62f7f2f00b444a43952d75e99694f6e92aa1a558`, mergedAt 2026-12-28T16:48:03Z; checks green (3.10/3.12/3.13, f64 x64/ARM64, audit, GitGuardian). U1-4 remains partial.
- 2026-12-28: شريحة U1-4 shrinking: إضافة shrinking حتمي لمدخلات differential عند mismatch + اختبار harness evidence (ليس برهانًا). U1-4 ما زال جزئيًا.
- 2026-12-28: U1-4 malformed-input slice: added seeded/boundary malformed-input tests (`tests/test_malformed_input_u1_4.py`) and fixed parse/load boundary to reject non-finite float literals (`1e309` -> inf) and non-finite JSON numbers/constants (NaN/Infinity). PR #310 merged (squash) `ba7a98fefbe81245f1e69a84fb7a0f18c847b272`, mergedAt 2026-12-28T16:29:46Z; branch deleted; required checks green (3.10/3.12/3.13, f64 x64/ARM64, audit, GitGuardian).
- 2026-12-28: شريحة U1-4 malformed-input: اختبارات malformed/seeded + رفض literals/أرقام غير منتهية (NaN/Infinity/overflow float) عند parse/load.
- 2026-12-29: Audit batch 24 (conformance fixtures): read 12 more small conformance files line-by-line; no confirmed bug; ledger updated.
- 2026-12-29: Audit batch 23 (conformance fixtures): read 12 more small conformance files line-by-line; no confirmed bug; ledger updated.
- 2026-12-29: Audit batch 22 (conformance fixtures): read 12 more small conformance files line-by-line; no confirmed bug; ledger updated.
- 2026-12-29: Audit batch 21 (conformance fixtures): read 12 more small invalid conformance files line-by-line; no confirmed bug; ledger updated.
- 2026-12-29: Audit batch 20 (conformance fixtures): read 12 more small conformance files line-by-line; no confirmed bug; ledger updated.
- 2026-12-29: Audit batch 19 (conformance fixtures): read 12 more small invalid conformance files line-by-line; no confirmed bug; ledger updated.
- 2026-12-29: Audit batch 18 (conformance fixtures): read 12 more small conformance files line-by-line; no confirmed bug; ledger updated.
- 2026-12-29: Audit batch 17 (conformance fixtures): read 12 more small conformance files line-by-line; no confirmed bug; ledger updated.
- 2026-12-29: Audit batch 16 (conformance fixtures): read 12 more small invalid conformance files line-by-line; no confirmed bug; ledger updated.
- 2026-12-29: U1-4 malformed coverage: added u64 const malformed/boundary rejection test (negative/overflow/NaN/Inf/bool/float). Evidence only.
- 2026-12-29: Audit batch 15 (conformance fixtures): read 12 more small conformance files line-by-line; no confirmed bug; ledger updated.
- 2026-12-29: U1-4 malformed coverage: added u64 malformed/boundary input rejection test (negative/overflow/NaN/Inf/bool/float). Evidence only.
- 2026-12-29: Audit batch 14 (conformance fixtures): read 12 more small conformance files line-by-line; no confirmed bug; ledger updated.
- 2026-12-29: U1-4 coverage slice: added u64 checked arithmetic/comparison differential boundaries + 60 seeded cases (interpreter vs Python). Evidence only.
- 2026-12-28: Audit batch 13 (conformance fixtures): read 12 small conformance files line-by-line (empty/unterminated/const/capability/i64 expected fixtures); no confirmed bug; ledger updated.
- 2026-12-28: S1-4 conformance slice: added f64m transpose/matmul valid+invalid conformance cases (interpreter/compiled conformance green). WASM still outstanding.
- 2026-12-28: S4-6 experimental optional signing (owner-approved default): HMAC-SHA256 signed-receipt wrapper (`nova.signed-receipt/0.1`) proves key possession over receipt digest only; not public authorship/identity/truth. Tests added.
- 2026-12-28: S4-3 marked DONE with evidence: `replay_archive_finding`/execution replay exists in `src/nova/archive.py`; `tests/test_archive_bridge.py` (13 tests) passes.
- 2026-12-28: S2-4 conformance target (owner-unblocked): added Explorer structural-permutation fixture generated from MDM1.org JS (`tests/fixtures/structural-permutation-reference.json`) + Python mirror (`tools/explorer_structural_reference.py`) + test asserting identical numbers for same data/seed (`tests/test_structural_permutation_s2_4.py`).
- 2026-12-28: Owner (md1god) approved MDM1.org unblock/merge and waived human review. S4-4 marked DONE with evidence: MDM1.org main already contains receipt submit/re-execute/verified-failed-unsupported UI (`Explorer/research/mufassir.js` + `nova-runtime-client.js` + `nova-verify.mjs`, tests/README). S2-4 remains blocked only by missing shared-fixture identical-number evidence (approval no longer blocking).
- 2026-12-28: Audit batch 12 (autopilot, 1 file / 1512 lines; total audited 59/474): chunked line-by-line review of `tools/autopilot.py`. Confirmed issue recorded then fixed in follow-up PR (failing test first): `discard_rejected()` now drops all staged changes for non-policy rejections (checks/review), while preserving policy-violation salvage behavior.
- 2026-12-28: دفعة تدقيق 12 (autopilot.py): إصلاح مؤكد (failing-test-first) في `discard_rejected`؛ حالات الرفض غير policy تُسقط كل التغييرات المرحّلة، مع الإبقاء على salvage لحالة policy-violation فقط.
- 2026-12-28: Audit batch 11 (tools slice, 12 files / 1695 lines; total audited 58/474): line-by-line review of `op_catalog.py`, `make_obs_fixture.js`, `make_diabetes_scan.py`, `make_iris_experiment.py`, `power_reference_oracle.py`, `matrix_reference_oracle.py`, `explore_muqattaat*.py`, `explore_quran.py`, `prune_superseded_dependabot.py`, `reproducibility_experiment.py`, `stats_reference_oracle.py`. No confirmed bug found.
- 2026-12-28: دفعة تدقيق 11 (tools): مراجعة سطرية لـ 12 ملف أدوات/استكشاف؛ لا bug مؤكد. الإجمالي 58/474.
- 2026-12-28: Audit batch 10 (web verifier, 1 file / 1626 lines; total audited 46/474): chunked line-by-line re-audit of `web/nova-verify.mjs` after S2-3 chi-square fix; no confirmed bug found. S2-3 remains partial.
- 2026-12-28: دفعة تدقيق 10 (web verifier): إعادة مراجعة سطرية لـ `web/nova-verify.mjs` بعد إصلاح chi-square؛ لا bug مؤكد. S2-3 ما زال جزئيًا.
- 2026-12-28: Audit batch 9 (workflows/config, 10 files / 616 lines; total audited 45/474): reviewed dependabot/gitignore/license and all workflows (`autopilot`, `drain-stale-tests`, `prune-merged-branches`, `prune-superseded-dependabot`, `repository-maintenance-trigger`, `sqrt-macos`, `tests`). No confirmed bugs; autopilot triggers/schedule/concurrency/if/secrets preserved.
- 2026-12-28: دفعة تدقيق 9 (workflows/config): مراجعة 10 ملفات (616 سطرًا؛ الإجمالي 45/474) بلا bugs مؤكدة؛ قيود autopilot محفوظة.
- 2026-12-28: Audit batch 8 (core meta, 6 files / 1884 lines; total audited 35/474): reviewed `__init__.py`, `errors.py`, `catalog.py`, `contracts.py`, `units.py`, `tensor.py`. Small hardening: `NovaError.__repr__` now includes code/category/message (test added). No other confirmed bugs.
- 2026-12-28: دفعة تدقيق 8 (core meta): مراجعة 6 ملفات (1884 سطرًا؛ الإجمالي 35/474) + hardening بسيط لـ `NovaError.__repr__` مع test. لا bugs مؤكدة أخرى.
- 2026-12-28: Audit batch 7 (core utils, 6 files / 971 lines; total audited 29/474): line-by-line review of `src/nova/bytes.py`, `int64.py`, `uint64.py`, `cli.py`, `conformance.py`, `text.py`; no confirmed bugs fixed.
- 2026-12-28: دفعة تدقيق 7 (core utils، 6 ملفات / 971 سطرًا؛ الإجمالي 29/474): مراجعة سطرية لملفات الأدوات الأساسية؛ لا bugs مؤكدة.
- 2026-12-28: U1-4 (partial): added seeded/boundary differential tests (`tests/test_differential_u1_4.py`) comparing interpreter vs Python backend, WASM subset, and browser verifier receipts (skip unsupported). Fixed WASM C6 mismatch: overflow/div-zero/precondition/iteration-limit were returned as validation/error; now preserve structured execution/resource codes/categories.
- 2026-12-28: U1-4 (جزئي): اختبارات differential seeded + boundary values (interpreter vs Python/WASM/browser verifier). إصلاح mismatch في WASM: أخطاء overflow/div-zero/precondition/iteration-limit أصبحت تُحفظ كأكواد تنفيذ/مورد C6 بدل validation.
- 2026-12-28: CLI: added `--json` error output using stable C6 error codes with a short fix hint per code.
- 2026-12-28: CLI: إضافة إخراج خطأ JSON عبر `--json` مع أكواد C6 المستقرة + hint إصلاح قصير.
- 2026-12-28: Tooling: added `tools/diff_guard.py` to flag removed/weakened assertions, requires/ensures, and expected values in diffs (run before merge; justify hits in PR).
- 2026-12-28: أدوات: إضافة `tools/diff_guard.py` لكشف assertions/requires/ensures/expected values المحذوفة/المُضعفة في diff (يُشغّل قبل merge ويُبرَّر أي hit في PR).
- 2026-12-28: S2-3 follow-up fix: browser verifier `chi_square` used fixed-point Decimal scale and rejected valid very-small p-values (e.g. 300/1/1/300, 400/1/1/400). Replaced with floating-decimal (120 sig digits) + regression test; true binary64 underflow still rejected. `web/nova-verify.mjs` set back to pending in audit ledger.
- 2026-12-28: إصلاح متابعة S2-3: `chi_square` في متحقق المتصفح كان يستخدم Decimal ثابت المقياس ويرفض p-values صغيرة جدًا صحيحة (مثل 300/1/1/300). استُبدل بحساب عشري عائم (120 رقمًا معنويًا) + اختبار regression؛ underflow الثنائي الحقيقي ما زال مرفوضًا. أُعيد `web/nova-verify.mjs` إلى pending في LEDGER.
- 2026-12-28: S2-3 follow-up fix: browser verifier `chi_square` used fixed-point Decimal scale and rejected valid very-small p-values (e.g. 300/1/1/300, 400/1/1/400). Replaced with floating-decimal (120 sig digits) + regression test; true binary64 underflow still rejected. `web/nova-verify.mjs` set back to pending in audit ledger.
- 2026-12-28: Audit batch 6 (numeric/stats core, 1 file / 1172 lines; total audited 24/474): line-by-line review of `src/nova/numeric.py`; no confirmed bugs fixed.
- 2026-12-28: دفعة تدقيق 6 (نواة numeric/stats، ملف واحد / 1172 سطر؛ الإجمالي 24/474): مراجعة سطرية لـ `src/nova/numeric.py` بدون Bugs مؤكدة.
- 2026-12-28: S2-3 (partial, browser stats parity): added deterministic stats ops to `web/nova-verify.mjs` (`chi_square`, `p_adjust.bonferroni/bh`, `confirm.bh`, `split.discovery/holdout`) with failing-first browser verifier test; PRNG-based stats ops remain unsupported in browser.
- 2026-12-28: S2-3 (جزئي، تكافؤ إحصاء المتصفح): إضافة ops إحصائية حتمية لمحقق المتصفح مع اختبار failing-first؛ ops المعتمدة على PRNG ما زالت unsupported في المتصفح.
- 2026-12-28: Audit batch 5 (receipts/archive/evidence, 5 files; total audited 23/474): line-by-line review of `src/nova/json_limits.py`, `src/nova/obs.py`, `src/nova/receipt.py`, `src/nova/archive.py`, `src/nova/experiment.py`; no confirmed bugs fixed.
- 2026-12-28: دفعة تدقيق 5 (الإيصالات/الأرشيف/الأدلة، 5 ملفات؛ الإجمالي 23/474): مراجعة سطرية بدون Bugs مؤكدة.
- 2026-12-28: Audit batch 4 (Python/WASM backends, 2 files; total audited 18/474): line-by-line review of `src/nova/pybackend.py` and `src/nova/wasm.py`; no confirmed bugs fixed.
- 2026-12-28: دفعة تدقيق 4 (خلفيات Python/WASM، ملفان؛ الإجمالي 18/474): مراجعة سطرية بدون Bugs مؤكدة.
- 2026-12-28: Audit batch 3 (core interpreter/validator + loops/regions, 3 files; total audited 16/474): line-by-line review of `src/nova/core.py`, `src/nova/loops.py`, `src/nova/regions.py`; no confirmed bugs fixed.
- 2026-12-28: دفعة تدقيق 3 (المفسر/المحقق core + loops/regions، 3 ملفات؛ الإجمالي 16/474): مراجعة سطرية بدون Bugs مؤكدة.
- 2026-12-28: Audit batch 2 (web verifier/assets, 3 files; total audited 13/474): line-by-line review of `web/nova-verify.mjs`, `web/style.css`, `web/sample-receipt.json`; no confirmed bugs fixed.
- 2026-12-28: دفعة تدقيق 2 (محقق الويب/ملفات الويب، 3 ملفات؛ الإجمالي 13/474): مراجعة سطرية لـ `web/nova-verify.mjs` و`web/style.css` و`web/sample-receipt.json`؛ بدون Bugs مؤكدة.
- 2026-12-28: Audit batch 1 (workflows + independent verifier + web shell, 10 files / 474 tracked): read every line, no confirmed bugs fixed; recorded in `docs/audit/LEDGER.tsv`. External reusable workflow `md1god/MD-automation@...` is pinned by SHA (noted as supply-chain trust boundary).
- 2026-12-28: دفعة تدقيق 1 (workflows + independent verifier + واجهة web، 10 ملفات من 474): قراءة كل الأسطر، بدون Bugs مؤكدة تحتاج إصلاح؛ تم التسجيل في `docs/audit/LEDGER.tsv`. الاعتماد على workflow خارجي مُثبّت بـ SHA (ملاحظة حدود ثقة سلسلة التوريد).
- 2026-12-28: S6-1 operation catalog + experiment proposal validation/replay added (`nova.operation-catalog/0.1` generated from registered ops). Proposals are accepted only after schema validation, a real hypothesis-test declaration, and deterministic replay. With supplied raw `observations`, NOVA recomputes p-values by executing the declared test (`p_values_recomputed=true`); without observations it replays derivation from supplied p-values only (`p_values_recomputed=false`). No model is called. STATUS: complete.
- 2026-12-30: U1-3 adds generated operation passports in docs/operation-passports.json and an operation-level support table in docs/support-matrix.md. Snapshot: 104 registered Core operations; registry/type-subset support is 104 validator/interpreter/Python, 95 browser, 44 WASM and 18 native C11. Passports record signatures, effects, authority, type subsets and resource bounds; this is not proof of cross-backend semantic equivalence. Status: partial; CI verified in run [52707770366](https://github.com/md1god/NOVA/actions/runs/52707770366).
- 2026-12-30: U6-1 adds a versioned scalar C ABI v0.1 for checked i32 add/div and u64 add/sub, with fixed-width inputs, caller-owned output pointers, status codes, and a Python ctypes adapter. Linux C11 warnings-as-errors interop tests plus Python 3.10/3.12/3.13 and x64/ARM64 CI passed in run [52720701824](https://github.com/md1god/NOVA/actions/runs/52720701824); this is partial and does not claim a full Core ABI or cross-platform ABI.
- 2026-12-30: U9-1 adds explicit v0.1 platform/backend descriptors and capability declarations for Windows, macOS, Linux, iOS, Android and Web. CI passed in run [52720349222](https://github.com/md1god/NOVA/actions/runs/52720349222); this reports declared targets only and does not implement native UI, OS permissions or device services.
- 2026-12-30: U14-1 adds a provider-neutral v0.1 envelope, exact protocol-version negotiation, bounded duplicate-key-rejecting JSON decoding, Core operation discovery and capability manifests. CI passed in run [52721008840](https://github.com/md1god/NOVA/actions/runs/52721008840); schemas/digests do not authenticate peers or grant capabilities, and transport/remote execution remain unimplemented.
- 2026-12-30: U1-3 يضيف جوازات عمليات مولّدة وجدول دعم تفصيليًا لـ104 عملية Core؛ أظهر الفحص 104 للمحقق/المفسر/Python و95 للمتصفح و44 لـWASM و18 لـNative C11. اجتاز CI في التشغيل [52707770366](https://github.com/md1god/NOVA/actions/runs/52707770366)، لكن هذا جرد للتسجيل والدعم وليس إثباتًا للتكافؤ الدلالي بين الخلفيات.
- 2026-12-30: U6-1 يضيف واجهة C ABI v0.1 لعمليات i32 وu64 المحدودة مع مؤشرات إخراج يملكها المستدعي ورموز حالة ثابتة وواجهة Python ctypes. اجتازت اختبارات C11 ومصفوفة Python ومرجعا x64/ARM64 التشغيل [52720701824](https://github.com/md1god/NOVA/actions/runs/52720701824)؛ وتظل الشريحة جزئية ولا تمثل ABI كاملًا للنواة.
- 2026-12-30: U9-1 يضيف واصفات صريحة للمنصة/الخلفية وإعلانات قدرات للأنظمة Windows وmacOS وLinux وiOS وAndroid والويب. اجتازت الاختبارات التشغيل [52720349222](https://github.com/md1god/NOVA/actions/runs/52720349222)؛ ولا يعني ذلك تنفيذ واجهة أصلية أو صلاحيات النظام أو خدمات الأجهزة.
- 2026-12-30: U14-1 يضيف غلاف رسائل محايدًا للمزوّد بإصدار 0.1 وتفاوض الإصدارات واكتشاف عمليات Core وبيانات قدرات محدودة. اجتازت الاختبارات التشغيل [52721008840](https://github.com/md1god/NOVA/actions/runs/52721008840)؛ ولا تثبت المخططات والبصمات هوية الأقران أو تمنح صلاحيات، ولا يوجد نقل شبكي أو تنفيذ بعيد.
- 2026-12-28: تمت إضافة S6-1 (كتالوج عمليات + تحقق/إعادة تشغيل مقترح التجربة). الكتالوج `nova.operation-catalog/0.1` يُولَّد من العمليات المسجلة، ولا يُقبل المقترح إلا بعد تحقق مخطط واختبار فرضية حقيقي وإعادة تشغيل حتمية. عند توفير `observations` الخام يعيد NOVA حساب قيم p بتنفيذ الاختبار المصرّح به (`p_values_recomputed=true`)؛ وبدونها يعيد فقط اشتقاق قيم p المورَّدة (`p_values_recomputed=false`). لا يتم استدعاء أي نموذج. الحالة: مكتمل.
- 2026-12-28: S0-2 documentation-and-pinning slice completed by direct audit: `docs/S0-2-EXACT-RULES.md` now matches the rules enforced today and `tests/test_s0_2_exact_rules.py` pins each documented control-flow, budget, input-binding, error and receipt rule (36 tests); no runtime behavior changed.
- 2026-12-28: اكتملت شريحة توثيق وتثبيت S0-2 في التدقيق المباشر: ملف `docs/S0-2-EXACT-RULES.md` يطابق القواعد المنفذة حاليًا و`tests/test_s0_2_exact_rules.py` يثبّت كل قاعدة موثقة للتحكم والمدخلات والميزانية والأخطاء والإيصالات (36 اختبارًا) دون تغيير سلوك التنفيذ.
- 2026-12-27: Autopilot now prints provider errors instead of hiding them behind a `build` header. Run 52108611487 tested 18 candidates: 17 failed the filesystem-edit probe (nine build-only responses, seven upstream server errors, one false success); only one passed. A separate 429 reproduction was silent until timeout, but the original run's exact provider causes were not preserved. The probe timeout is 300 s again.
- 2026-12-27: الطيار الآلي صار يعرض أخطاء المزوّد بدل إخفائها خلف ترويسة `build`. فحص التشغيل 52108611487 ثمانية عشر نموذجًا: فشل 17 في اختبار إنشاء الملف (تسع استجابات build فقط، وسبعة أخطاء خادم، ونجاح وهمي واحد)، ولم ينجح إلا نموذج واحد. إعادة إنتاج منفصلة لخطأ 429 ظلت صامتة حتى المهلة، لكن أسباب أخطاء التشغيل الأصلي لم تُحفظ بدقة. عادت مهلة الاختبار إلى 300 ثانية.
- 2026-12-27: Autopilot with several workers: starting a task ran `git worktree prune`, which removed the registration of every other running task (their directories belong to another user), so their work was lost. Worktrees are now locked and never pruned during a run.
- 2026-12-27: الطيار الآلي مع عدة عمال: بدء أي مهمة كان يشغّل `git worktree prune` فيحذف تسجيل كل المهام الجارية (مجلداتها ملك مستخدم آخر) فيضيع عملها. مساحات العمل صارت مقفلة ولا تُنظَّف أثناء التشغيل.
- 2026-12-27: Units library and capability cleanup, from an external audit: conversions, comparison and uncertainty no longer overflow, underflow or lose values silently (an unrepresentable result is now an error); values are immutable; the seventh dimension is `luminous_intensity` with `cd`; a closed capability grants nothing, a failed release can be retried, and the CLI releases its grants.
- 2026-12-27: مكتبة الوحدات وتحرير الصلاحيات، من تدقيق خارجي: التحويل والمقارنة وعدم اليقين لم تعد تفيض أو تتلاشى أو تضيع قيمها بصمت (النتيجة غير القابلة للتمثيل صارت خطأً)، والقيم غير قابلة للتغيير، والبعد السابع `luminous_intensity` مع `cd`، والصلاحية المغلقة لا تمنح شيئًا، والتحرير الفاشل يمكن إعادته، وواجهة CLI تحرّر ما منحته.
- 2026-12-27: Fixed a silent autopilot stall: under CI isolation a hung model could not be killed (it runs as another user), probes took one to two hours, the 60-minute budget ran out and runs finished green without attempting any task. The limit is now enforced as the task user, the budget starts after setup, and a run with ready tasks and no attempt fails.
- 2026-12-27: إصلاح توقف صامت في الـautopilot: مع العزل في CI لم يكن ممكنًا قتل نموذج معلّق (لأنه يعمل بمستخدم آخر)، فاستغرق فحص النماذج ساعة إلى ساعتين، وانتهت مهلة الـ60 دقيقة، وظهرت التشغيلات خضراء دون محاولة أي مهمة. صارت المهلة تُفرض بمستخدم المهمة، وتبدأ الميزانية بعد التجهيز، ويفشل التشغيل الذي لديه مهام جاهزة ولم يحاول أيًا منها.
- 2026-12-27: Autopilot preflight no longer dies on a quota blip: models are probed one at a time per provider (providers in parallel, so our own burst does not trip per-minute limits), transient failures (quota, server error) are probed again every 2 minutes until 3 models work or the run deadline, permanent ones (`Not found for account`) are dropped, a dead NVIDIA model was removed, and a missing probe file now lists the worktree. The 3-model review quorum is unchanged.
- 2026-12-27: الفحص المسبق للـautopilot لم يعد يفشل عند أول انقطاع حصة: تُفحص النماذج واحدًا واحدًا لكل مزوّد (والمزوّدون بالتوازي حتى لا نكسر حدود الدقيقة بأنفسنا)، وتُعاد محاولة الأعطال المؤقتة (حصة، خطأ خادم) كل دقيقتين حتى يعمل 3 نماذج أو ينتهي وقت التشغيل، وتُحذف الدائمة (`Not found for account`)، وأُزيل نموذج NVIDIA الميت، وغياب ملف الفحص يطبع محتويات مجلد العمل. نصاب المراجعة (3 نماذج) لم يتغير.
- 2026-12-27: Autopilot now prints, before probing models, whether each provider key reached the run and whether the provider accepts it (status code only, never the key), so "quota exhausted" can be told apart from a key that is missing or rejected.
- 2026-12-27: الـautopilot يطبع الآن قبل فحص النماذج هل وصل مفتاح كل مزوّد للتشغيل وهل يقبله المزوّد (رمز الحالة فقط دون المفتاح)، ليتميّز «انتهاء الحصة» عن مفتاح مفقود أو مرفوض.
- 2026-12-26: Autopilot speed-up: with `--ci dispatch` the local gate is now unit tests + interpreter conformance (the full matrix, including WASM and the Python backend, still runs on GitHub before any merge), and the rebased branch is no longer tested twice. Six workers share two CPU cores, so duplicated full runs were the main local cost.
- 2026-12-26: تسريع الـautopilot: مع `--ci dispatch` صارت البوابة المحلية اختبارات الوحدات + اختبارات المفسّر فقط (المصفوفة الكاملة بما فيها WASM ومترجم Python تُشغَّل على GitHub قبل أي دمج)، ولم يعد الفرع المُعاد تأسيسه يُختبر مرتين. ستة عمال يتشاركون نواتين، فتكرار التشغيل الكامل كان أكبر كلفة محلية.
- 2026-12-26: All 111 open items of `docs/ROADMAP-UNIVERSAL.md` (Stages 0-18) are now autopilot tasks `U<stage>-<n>` (125 tasks with the 14 earlier ones; the DOCS task ticks boxes at the end). A change is merged automatically once the tests, the CI and an independent model review pass. Queued is not done: nothing here is ticked yet.
- 2026-12-26: كل البنود المفتوحة الـ111 في `docs/ROADMAP-UNIVERSAL.md` (المراحل 0-18) صارت مهام للـautopilot باسم `U<المرحلة>-<الرقم>` (125 مهمة مع الـ14 السابقة؛ ومهمة DOCS تعلّم الخانات في النهاية). يُدمج التغيير تلقائيًا متى نجحت الاختبارات والـCI ومراجعة نموذج مستقل. «في الطابور» لا يعني «تم»: لم يُعلَّم شيء بعد.
- 2026-12-26: Autopilot runs now stop starting new work after 60 minutes (was 300) so logs appear sooner; a run that merged something chains into the next one at once. A 5 h run was found stuck on old code and was cancelled.
- 2026-12-26: تتوقف تشغيلات الـautopilot عن بدء عمل جديد بعد 60 دقيقة (كانت 300) لتظهر السجلات أسرع؛ والتشغيل الذي دمج شيئًا يتسلسل فورًا إلى التالي. وُجد تشغيل عالق 5 ساعات بكود قديم فأُلغي.
- 2026-12-26: Faster autopilot: six tasks in parallel, one independent approval instead of two, shorter model timeouts (30 min to write, 10 to review), and a push race re-runs CI instead of rewriting the work.
- 2026-12-26: تسريع الـautopilot: ست مهام بالتوازي، وموافقة مستقلة واحدة بدل اثنتين، ومهلة أقصر للنماذج (30 دقيقة للكتابة و10 للمراجعة)، وتعارض الدفع يعيد CI بدل إعادة كتابة العمل.
- 2026-12-26: The autopilot no longer merges unreviewed changes (reverses the `[unreviewed]` path from #219): it waits for a model other than the author, or leaves the task for a later run.
- 2026-12-26: لم يعد الـautopilot يدمج تغييرات بلا مراجعة (يُلغي مسار `[unreviewed]` من #219): ينتظر نموذجًا غير الكاتب، أو يترك المهمة لتشغيل لاحق.
- 2026-12-26: Autopilot fix: model names with two slashes were skipped, so the OpenRouter and Groq keys had never been used; rejected files are now restored before the next attempt, and stray edits to the shared ledger are dropped instead of failing the attempt.
- 2026-12-26: إصلاح الـautopilot: أسماء النماذج ذات الشرطتين المائلتين كانت تُهمل، فلم يُستخدم مفتاحا OpenRouter وGroq قط؛ وصارت الملفات المرفوضة تُستعاد قبل المحاولة التالية، وتُهمل تعديلات السجل المشترك بدل إفشال المحاولة.
- 2026-12-26: Autopilot chaining fix: the next run now starts only if the autopilot itself merged (commits by `nova-autopilot`), not whenever `main` moved for any reason; a cancelled run had chained itself because other PRs moved `main`.
- 2026-12-26: إصلاح التسلسل: التشغيل التالي لا يبدأ إلا إذا دمج الـautopilot نفسه (التزامات `nova-autopilot`) وليس كلما تحرّك `main` لأي سبب؛ تشغيل ملغى كان قد سلسل نفسه لأن PRs أخرى حرّكت `main`.
- 2026-12-26: Correction: the autopilot schedule is now hourly (it had been lengthened to 12 h by mistake). Inside a run the next task starts the moment a worker is free; after a run that merged something the next run starts at once; the hourly schedule only retries when nothing merged (e.g. quotas reset).
- 2026-12-26: تصحيح: جدولة الـautopilot صارت كل ساعة (كانت قد طُوّلت إلى 12 ساعة بالخطأ). داخل التشغيل تبدأ المهمة التالية فور فراغ أي عامل؛ وبعد تشغيل دمج شيئًا يبدأ التالي فورًا؛ والجدولة الساعية لا تُعيد المحاولة إلا حين لم يُدمج شيء (مثل تجدد الحصص).
- 2026-12-26: Autopilot also uses Mistral (`MISTRAL_API_KEY` secret; models devstral/codestral are probed like the others and dropped if unavailable). Cerebras is not added: it asked for a payment card.
- 2026-12-26: يستخدم الـautopilot Mistral أيضًا (سر `MISTRAL_API_KEY`؛ تُفحص النماذج devstral وcodestral كغيرها وتُستبعد إن لم تتوفر). لم يُضَف Cerebras لأنه طلب بطاقة دفع.
- 2026-12-26: Autopilot first live run found two bugs, fixed: agents worked in the main checkout instead of their task folder (now `--dir` + `PWD`), and Gemini needed `GOOGLE_GENERATIVE_AI_API_KEY` (mapped from the `GEMINI_API_KEY` secret).
- 2026-12-26: التشغيل الحي الأول للـautopilot كشف خطأين وصُحّحا: الوكلاء كانوا يعملون في نسخة main بدل مجلد مهمتهم (صار `--dir` و`PWD`)، وGemini يحتاج `GOOGLE_GENERATIVE_AI_API_KEY` (يُربط من سر `GEMINI_API_KEY`).
- 2026-12-26: Autopilot now chains: a run that moved `main` immediately starts the next run; a run that merged nothing does not (no failure loop). The schedule is now every 12 hours as a slow retry.
- 2026-12-26: التشغيل المتسلسل للـautopilot: أي تشغيل غيّر `main` يبدأ التشغيل التالي فورًا، وأي تشغيل لم يدمج شيئًا لا يبدأ آخر (فلا حلقة فشل). الجدولة صارت كل 12 ساعة كإعادة محاولة بطيئة.
- 2026-12-26: Spec gaps closed (docs only): `spec/NOVA-IR-v0.1.md` now documents u64 (§22), `str` + `arabic_1` normalization limits (§23), `core.stats.fisher_exact` and `core.stats.bootstrap_ci.median` (§24), and `core.i32.trace` (§25), each checked against the code.
- 2026-12-26: سدّ فجوات المواصفة (وثائق فقط): توثّق `spec/NOVA-IR-v0.1.md` الآن `u64` (§22) و`str` وحدود تطبيع `arabic_1` (§23) و`core.stats.fisher_exact` و`core.stats.bootstrap_ci.median` (§24) و`core.i32.trace` (§25)، وكلٌّ منها مقارَن بالكود.
- 2026-12-26: Browser verifier tests now also pin Python-whitespace parity (Unicode whitespace in graph/node/output names is rejected like Python's `str.strip`); test-only, ported from a stale branch.
- 2026-12-26: اختبارات متحقق المتصفح تثبّت الآن تطابق تعريف المسافات البيضاء مع Python (مسافات يونيكود في أسماء الرسوم والعقد والمخرجات تُرفض كما في `str.strip`)؛ اختبارات فقط.
- 2026-12-25: S2-2 compiled-Python cancellation parity: `execute_module_compiled(..., cancelled=...)` checks cooperative cancellation at graph-node, loop-iteration/body-node, and selected conditional-subgraph safe points; structured error payloads are compared against the reference interpreter. Arbitrary host code is not interrupted; Browser/WASM error surfaces remain separate.
- 2026-12-25: تطابق الإلغاء في Python المترجم ضمن S2-2: يفحص `execute_module_compiled(..., cancelled=...)` الإلغاء التعاوني عند عقد الرسم البياني وتكرارات الحلقات وعقد أجسامها والفروع الشرطية المختارة؛ وتقارن الاختبارات بيانات الأخطاء المنظمة بالمفسّر المرجعي. لا يوقف NOVA شيفرة المضيف الاعتباطية، وتظل واجهات أخطاء المتصفح وWASM منفصلة.
- 2026-12-25: S4-2 partial explicit bridge: `nova.archive.execute_archive_graph` binds validated OBS `raw`/`measurements` paths to a caller-supplied graph with exact scalar typing and explicit `f64[]` shapes; the returned execution envelope binds the receipt to the exact archive SHA-256, record id, and input paths. Export rechecks those bindings before appending `analysis.receipt` with provenance digests. No automatic graph inference or S4-3 archive-only replay.
- 2026-12-25: جسر صريح جزئي لـS4-2: تربط `nova.archive.execute_archive_graph` مسارات `raw` و`measurements` من أرشيف OBS متحقق برسم NOVA يقدمه المستدعي، مع فحص الأنواع المفردة والشكل الصريح لـ`f64[]`؛ ويربط غلاف التنفيذ الإيصال ببصمة الأرشيف ومعرّف السجل والمسارات، ويعيد التصدير فحصها قبل إضافة `analysis.receipt` مع بصمات المصدر. لا يوجد استنتاج تلقائي للرسم أو إعادة تشغيل S4-3 من الأرشيف وحده.
- 2026-12-25: تنفيذ جزئي لـS1-4: سُجلت العمليتان `core.f64m.transpose` و`core.f64m.matmul` فوق مصفوفات `f64[]` بترتيب الصفوف وأبعاد صريحة في المفسّر وواجهة Python المترجمة. تُقرب نواتج الضرب إلى f64 وتُجمع عناصر كل خلية بوحدات binary64 صحيحة مع تقريب نهائي واحد، مع حد مستقل للعمل عبر `Limits.max_matrix_work`. يدعم المتصفح العمليتين الآن، بينما لا يزال WASM غير مدعوم، لذلك لم تكتمل S1-4. ويغطيهما مرجع مستقل بالكسور الدقيقة و80 حالة مولدة على مساري Python.
- 2026-12-25: S1-4 partial runtime: registered `core.f64m.transpose` and `core.f64m.matmul` over explicit row-major `f64[]` shapes in the interpreter and compiled Python backend. Products round to f64; each output cell uses an exact binary64-unit superaccumulator and one final rounding; matrix work is bounded by `Limits.max_matrix_work`. Browser supports the operations; WASM remains unsupported, so S1-4 is not complete. An independent stdlib-only exact-rational oracle and 80 generated cases cover both Python paths.

- 2026-12-25: S1-3 partial WASM support: added scalar `u64` inputs/constants, checked arithmetic, unsigned comparisons/division/remainder, and checked i64↔u64 casts to the WASM backend. u64 is represented as an i64 bit pattern; host conversion preserves the full 64-bit range. Units/uncertainty types and u64 arrays remain unimplemented.
- 2026-12-25: دعم جزئي لـS1-3 في WASM: أُضيفت قيم `u64` المفردة كمدخلات وثوابت، والعمليات الحسابية المتحققة والمقارنات والقسمة والباقي غير الموقعة، والتحويلات المتحققة بين `i64` و`u64`. يُمثّل `u64` كنمط بتّي `i64` مع تحويل يحافظ على المجال الكامل عند حدود التشغيل. لا تزال وحدات القياس وعدم اليقين ومصفوفات `u64` غير منفذة.
- 2026-12-25: S1-4 matrix contract proposal: added `docs/spec/matrix-contract.md` with a bounded row-major `f64[]` matrix model, provisional transpose/matmul contracts, resource/determinism requirements, and ADR-0028 transcendental policy. This is specification-only; no matrix runtime operations are claimed.
- 2026-12-25: مقترح عقد المصفوفات S1-4: أُضيفت `docs/spec/matrix-contract.md` لنموذج مصفوفات محدود بترتيب الصفوف فوق `f64[]`، مع عقود مقترحة للنقل والضرب ومتطلبات الموارد والحتمية وسياسة ADR-0028. هذه مواصفة فقط ولا تعني تنفيذ عمليات المصفوفات.
- 2026-12-25: X-3 partial runtime slice: `nova.tensor.validate_descriptor` validates strict finite-f64 descriptors, and `extract_numeric_path` extracts explicitly shaped values only from validated OBS `raw`/`measurements` paths with record/path provenance. No Core tensor opcodes, archive-to-graph conversion, unit inference, or replay are implemented.
- 2026-12-25: شريحة تنفيذ جزئية لـX-3: تتحقق `nova.tensor.validate_descriptor` من واصفات f64 المنتهية وفق مخطط صارم، وتستخرج `extract_numeric_path` القيم ذات الأبعاد المحددة من مسارات `raw` أو `measurements` داخل أرشيف OBS تم التحقق منه، مع حفظ معرّف السجل ومسار المصدر. لم تُنفذ عمليات Tensor في Core ولا تحويل الأرشيف إلى رسم تنفيذي ولا استنتاج الوحدات أو إعادة التشغيل.

- 2026-12-25: S0-2 error-contract correction: `docs/ERROR-TAXONOMY.md` defines accepted-experimental machine-readable `code`, `category`, and `payload`; messages are non-normative. Migration is incomplete (legacy sites may use the default validation code), Python interpreter/compiled backend share structured codes for overlapping cases, and Browser/WASM retain separate error surfaces. S0-2 remains partial and the taxonomy is not frozen.
- 2026-12-25: Receipt documentation cleanup: fixed literal TAB/BEL control characters in the `receipt.py` v0.3 docstring and added a regression check; receipt semantics are unchanged.
- 2026-12-25: تصحيح توثيق أخطاء S0-2: يحدد `docs/ERROR-TAXONOMY.md` حقول `code` و`category` و`payload` القابلة للقراءة آليًا ضمن عقد تجريبي غير مجمّد؛ الرسائل النصية تشخيصية وليست جزءًا ثابتًا من العقد. لم يكتمل ترحيل جميع مواضع الأخطاء، وتتشارك واجهتا Python والمفسّر المترجم الرموز في الحالات المشتركة، بينما يحتفظ المتصفح وWASM بواجهات أخطاء منفصلة. تظل S0-2 جزئية.
- 2026-12-25: تنظيف توثيق الإيصالات: أُصلحت محارف TAB/BEL التحكمية داخل توثيق v0.3 في `receipt.py` وأُضيف اختبار يمنع عودتها؛ لم يتغير سلوك الإيصالات.



- 2026-12-29: S2-3 browser PRNG stats parity (complete for browser verifier stats): web/nova-verify.mjs now replays permutation_test.corr/mean_diff/spearman, bootstrap_ci.mean/corr/mean_diff/median, and scan.corr.p/scan.spearman.p with Python-vs-browser receipt parity (deterministic SplitMix64, same work limits). WASM unchanged. · تكافؤ إحصاءات المولّد شبه العشوائي PRNG في متحقق المتصفح للمهمة S2-3 (مكتمل ضمن نطاق إحصاءات المتصفح): يعيد `web/nova-verify.mjs` تشغيل اختبارات التبديل للارتباط ومتوسط الفرق وسبيرمان، وفواصل الثقة Bootstrap للمتوسط والارتباط ومتوسط الفرق والوسيط، وقيم p الخاصة بمسح الارتباط وسبيرمان. وتتطابق الإيصالات بين Python والمتصفح باستخدام تدفق SplitMix64 الحتمي وحدود العمل نفسها؛ ولم يتغير دعم WASM في هذه الشريحة.
- 2026-12-25: S2-3 partial (implementation PR #167; independent oracle #171; docs/conformance PR #174): `core.stats.fisher_exact` uses exact two-sided probability<=observed arithmetic and fails closed on positive-p underflow; `core.stats.chi_square` is Pearson 2x2 df=1 with a portable Decimal upper-tail calculation and no libm transcendental calls; `core.stats.bootstrap_ci.median` uses deterministic SplitMix64 resampling and an overflow-safe midpoint. Independent stdlib-only Fraction/Decimal/SplitMix64 oracle: 44 tests. Interpreter/Python conformance: 138/138 each; Browser/WASM remain unsupported and fail closed. S2-3 remains partial; these operations do not complete the full statistical roadmap item. · 2026-12-25: تحديث S2-3 بعد الدمج (#167) والمرجع المستقل (#171): نُفذت عمليات فيشر وكاي-تربيع وbootstrap للوسيط على المفسّر وPython فقط؛ المتصفح وWASM غير مدعومين. بقيت عناصر أخرى من المسار الإحصائي، لذلك لا تُعد المرحلة مكتملة.
- 2026-12-25: The local NOVA task orchestrator now treats `in_progress` task paths as reservations and will not schedule a conflicting `ready`/`partial` task; selected tasks also cannot overlap each other. It does not spawn agents or modify task state.
- 2026-12-25: أداة تنظيم مهام NOVA المحلية تعتبر مسارات المهام الجاري تنفيذها حجوزات قائمة، فلا تختار مهمة `ready` أو `partial` تتعارض معها، كما تمنع تداخل مسارات المهام المختارة مع بعضها. الأداة لا تشغّل وكلاء ولا تعدّل حالة المهام.
- 2026-12-25: Receipts v0.3 (S5-2): optional `nova.receipt/0.3` for graphs with capabilities records digest-covered `trustedBase` (validator/numeric-kernel/runtime identities) and exact per-step `assumptions` for `core.i32.trace` (`trace.write`; host grant assumed, external effect output outside the receipt), plus optional contracts; `0.1`/`0.2` unchanged. Python and browser verifiers enforce the schema and replay the trace subset under the declared assumption without performing effects (`tests/test_receipt.py`). Explicit trust/reproducibility metadata, not proof of host honesty.
- 2026-12-25: Maintainer accepted experimental Core v1 directions C1–C14 (not frozen, no independent review; S0-1 remains blocked) plus library-only transcendental functions, statistical extension APIs, power/MDE simulation, additive receipt v0.3 trusted-base metadata, manual JSON model proposals, and an Explorer/MDM1.org coordination contract prepared inside NOVA with no external edits. Optional signatures and proof-assistant/SMT selection are deferred. See `docs/CORE-V1-EXPERIMENTAL-ADRS.md` and `docs/ROADMAP-PROGRESS.md` for the queued implementation order.
- 2026-12-25: Worked finite-range identity examples: `examples/odd_square_identity.nova` (1+3+...+(2k-1)=k^2) and `examples/gauss_sum_identity.nova` (1+2+...+k=k(k+1)/2), each checked for k=1..10000 with `core.loop.fold` and `i64` under an `ensure` contract; receipts replay and mutated relations are refuted (`tests/test_finite_identity_examples.py`). Finite range only; these are not proofs for every k.
- 2026-12-23: Independent exact-rational `f64` oracle for scalar arithmetic, all six comparisons, negation, and absolute value: 169 unique input pairs (41 curated boundaries plus 128 seeded pairs), covering signed zeros, subnormals, overflow, underflow signs, and zero divisors; 2,028 JavaScript checks share the vectors with the Python entry paths. Runs alongside the 140-vector Decimal `sqrt` oracle per commit on Ubuntu x64/ARM64 (architecture checked) and in the separate scheduled/manual macOS workflow. Finite differential evidence, not a universal proof.
- 2026-12-23: Stage 8 (first step): experimental WebAssembly backend `src/nova/wasm.py` with a hand-written binary encoder (no external toolchain), run in Node. Subset only: `bool`, `i32`, `i64`, checked/wrapping arithmetic, comparisons, casts, constants, inputs, `requires`/`ensures` and `core.loop.fold`; f64, arrays, statistics, capabilities and trace raise "unsupported by the wasm backend" at compile time. Errors map to the interpreter's messages. `nova-conformance conformance --backend wasm` now reports skipped-unsupported cases separately (never as passes): 93 pass, 36 skipped, 0 failed. Tested differentially against the interpreter (conformance fixtures, 900 seeded random i32/i64 runs, the Collatz examples). One indicative benchmark run (`benchmarks/wasm_collatz.py`, shared 2-vCPU VM, Node v22): about 138 million loop-body evaluations per second in wasm vs about 111,000 for the Python backend and about 17,900 for the interpreter; this is a measurement of one machine, not a general performance claim, and the encoder is part of the trusted base with no sandbox claim.
- 2026-12-23: CLI fixes from the audit: a missing module file or a directory now says so instead of "Invalid NOVA JSON", and a repeated `--input NAME` is an error instead of silently keeping the last value. The audit also mutated about 2,200 receipts (with digests recomputed so only semantic checks can catch them): the browser verifier never accepted one that the Python verifier rejects.
- 2026-12-23: Bug fix found by an audit: with no `--graph`, the CLI, interpreter, Python backend and receipts ran the module's *first* graph, so `examples/collatz_loop.nova` failed ("unknown input 'start'") because its first graph is the loop body. They now run `main` if present, else the first graph (spec section 10). The audit also fuzzed the parser, validator and both executors (about 22,000 mutations, no crash other than NOVA errors), compared the two backends on 840 random runs (no difference) and checked the statistics against NumPy/SciPy on 800 random cases (no mismatch).
- 2026-12-23: Stage 7: memory budget `max_cells` (`--max-cells N`) for the interpreter: cells held by node results, fail closed, abstract count not bytes.
- 2026-12-23: Track S: percentile bootstrap intervals for effect sizes: `core.stats.bootstrap_ci.corr` (resampling pairs) and `core.stats.bootstrap_ci.mean_diff` (resampling each group). They report how large an effect is, not whether it is real; they do not replace holdout confirmation.
- 2026-12-23: Track S: `core.stats.scan.spearman.r|p`, the candidate-family scan with rank correlation (same family-size, work-limit and `adjusted_only` rules as the Pearson scan).
- 2026-12-23: Track S: `core.f64a.rank`, `core.f64a.corr.spearman`, `core.stats.permutation_test.spearman` (rank correlation, robust to outliers and monotone non-linearity; counted as raw p-values by `adjusted_only`).
- 2026-12-23: Worked example `examples/experiments/diabetes-scan/`: public diabetes data, split/scan/confirm and `adjusted_only` in one program with a replayable receipt (6 of 10 features confirmed; known associations, not a discovery, so 4g stays open). Explorer's `data.json` holds company configuration, not observations, so it was not analysed.
- 2026-12-23: Measured loop throughput on one cloud CPU (single run, `examples/collatz_loop.nova`, indicative only): Python backend about 170,000 body iterations per second, reference interpreter about 30,000. A Collatz-style search up to 10^9 starts would need about 10^11 iterations (days). Conclusion: classical number-theory ranges that are still open need native or WASM backends (Stage 8) and are mostly already exhausted by others; near-term discovery effort belongs on data that has not been mined (e.g. the Explorer corpora) with held-out validation, and every claim needs an independent reference check.
- 2026-12-23: Bounded data-dependent loops (`core.loop.fold`: body graph, state variables, `continue`, `max_iters`; the limit is an error, never a truncation). `examples/collatz_claim.nova` refutes a deliberately false claim with a verifiable receipt (a known fact; it demonstrates loop + i64 + violated `ensure`, not a discovery). Python executors and browser verifier (fixed 5,000,000 body-node replay cap).
- 2026-12-23: `i64` added as a general type (checked arithmetic, comparisons, explicit casts); Python executors and browser verifier (BigInt-based, with differential tests for arithmetic, comparisons, and casts). See docs/TYPE-OPERATION-MATRIX.md.
- 2026-12-22: Added the comprehensive universal-language roadmap and Stage 0 audit artifacts. The audit is a focused inspection, not a security audit or exhaustive source review. This is documentation and planning work; it does not claim that the planned compiler, standard library, SDK, application targets, agent protocol, proof system, or hardware capabilities have been implemented.

<div dir="rtl" lang="ar">

**خارطة الطريق المعتمدة**

أصبحت [خارطة طريق NOVA الشاملة](docs/ROADMAP-UNIVERSAL.md) المرجع الاستراتيجي الأساسي، وتتوفر [النسخة العربية الكاملة](docs/ROADMAP-UNIVERSAL.ar.md). وهي توسّع الرؤية من النموذج التجريبي v0.1 إلى لغة برمجة عامة ومعمارية تنفيذ موحدة، مع مترجم وبيئة تشغيل ومكتبات ومدير حزم وبيئة تطوير وتطبيقات ومواقع وألعاب وحوسبة علمية وأنظمة مضمنة، إضافة إلى التحقق المستقل وبروتوكول مفتوح لوكلاء الذكاء الاصطناعي.

هذه خطة مستقبلية وليست ادعاءً بأن الميزات المخططة موجودة الآن. تظل الشيفرة والاختبارات و[مصفوفة الدعم](docs/support-matrix.md) وسجل [FINDINGS.md](FINDINGS.md) المرجع لما نُفّذ فعلياً. ويمكن مراجعة [تدقيق الأساس وتحديثات التحقق اللاحقة](docs/AUDIT-BASELINE.md) و[نموذج التهديد](docs/THREAT_MODEL.md) و[سجل القرارات](docs/DECISION_REGISTER.md) و[مصفوفة مقارنة اللغات والمترجمات](docs/LANGUAGE-RESEARCH-MATRIX.md). ويوضح نموذج التهديد أن ميزانيات التنفيذ متاحة للمفسّر المرجعي فقط، وأن متحقق المتصفح يدعم مجموعة محددة من عمليات `f64` المفردة وعمليات `f64[]` الأساسية، دون ادعاء وجود عزل وقت تشغيل أو برهان شامل على تكافؤ الأعداد العائمة. عند خط أساس تدقيق 2026-12-23، احتوى جرد شجرة Git عند الالتزام `c902352` على 330 ملفًا متتبعًا (352 مدخلًا: 330 ملفًا و22 مجلدًا)، بينما ظلت مراجعة محتوى الشيفرة جزئية. وكان أحدث تشغيل ناجح بالكامل مسجل حينها لاختبارات الشيفرة على `main` هو الالتزام `90fddd7` ([التشغيل 51674153870](https://github.com/md1god/NOVA/actions/runs/51674153870))؛ أما الالتزام اللاحق `c902352` فكان توثيقيًا فقط واستثنته مرشحات مسارات Markdown من CI الخاص بالشيفرة والاختبارات. واجتاز فحص الأمان والجودة المنفصل [التشغيل 51674154474](https://github.com/md1god/NOVA/actions/runs/51674154474) بنجاح.

**مبادئ التنفيذ:** الحفاظ على العمل الحالي، ونواة دلالية واحدة، وعدم تغيير معنى البرنامج بين واجهات التنفيذ، وعدم إعلان ميزة منجزة بلا شيفرة واختبارات وأدلة، والفصل بين التنفيذ وقابلية الإعادة والتحقق من العقود والإثبات الرياضي، واشتراط العزل الأمني الحقيقي، وقياس الأداء قبل ادعاء التفوق. وتخضع تغييرات وكلاء الذكاء الاصطناعي للبوابات نفسها التي تخضع لها تغييرات البشر.

**المراحل:** تدقيق الأساس؛ تثبيت النواة؛ إكمال اللغة؛ الذاكرة والأمان؛ المترجم الأصلي؛ المكتبات ومدير الحزم؛ الربط باللغات الأخرى؛ WebAssembly والويب؛ بيئة التطوير؛ تطبيقات المكتب والهاتف؛ الألعاب والرسوميات؛ الاكتشاف العلمي؛ الإثبات والأمان؛ التوازي؛ بروتوكول الوكلاء؛ الاستضافة الذاتية؛ الأنظمة المضمنة والتشغيل؛ أبحاث العتاد؛ ثم المواصفة المفتوحة والحوكمة.

التفاصيل وبنود التنفيذ ومعايير الخروج في [الخارطة الشاملة](docs/ROADMAP-UNIVERSAL.md). أما [docs/roadmap.md](docs/roadmap.md) فيحتفظ بملاحظات المراحل التقنية القديمة للمجموعة الحالية v0.1.

**سجل التغييرات — 2026-12-23 (مرجع f64 الكسري):** أُضيف مرجع كسري دقيق لعمليات `f64` العددية والمقارنات الست والنفي والقيمة المطلقة على 169 زوج مدخلات فريدًا (41 قيمة حدّية و128 زوجًا ثابت البذرة)، تغطي الصفر بإشارتيه والأعداد تحت العادية والتجاوز وإشارات النقص تحت حدود التمثيل والقسمة على صفر، مع 2028 فحصًا في JavaScript تشترك في المتجهات مع مساري Python. يعمل إلى جانب مرجع `Decimal` للجذر التربيعي بـ140 متجهًا في CI لكل التزام على Ubuntu x64/ARM64 مع فحص المعمارية وفي Workflow macOS المنفصل المجدول واليدوي؛ وهي أدلة تفاضلية محدودة لا برهان شامل.

**سجل التغييرات — 2026-12-23:** مثال تطبيقي `examples/experiments/diabetes-scan/`: بيانات سكري عامة مع التقسيم والمسح والتأكيد و`adjusted_only` في برنامج واحد وإيصال قابل للإعادة (تأكدت 6 من 10 خصائص؛ ارتباطات معروفة وليست اكتشافًا، فيبقى بند 4g مفتوحًا). ملف Explorer `data.json` يحوي إعدادات الشركة لا ملاحظات فلم يُحلَّل. وفي نفس اليوم دمجت الجلسة الأخرى نوع `i64` والحلقات المحدودة `core.loop.fold` وقياس إنتاجية الحلقات.

**سجل التغييرات — 2026-12-23 (إصلاحات واجهة الأوامر):** ملف الوحدة غير الموجود أو المجلد صار يُبلَّغ عنه صراحةً بدل «Invalid NOVA JSON»، وتكرار `--input NAME` صار خطأً بدل الاحتفاظ الصامت بالأخير. وعُدِّل نحو 2200 إيصال عمدًا (مع إعادة حساب البصمات فلا يكشفها إلا الفحص الدلالي): لم يقبل متحقق المتصفح أي إيصال رفضه متحقق Python.

**سجل التغييرات — 2026-12-23 (تدقيق وإصلاح):** وُجد خطأ بالفحص: عند عدم تحديد `--graph` كانت واجهة الأوامر والمفسّر وbackend Python والإيصالات تشغّل **أول رسم** في الوحدة، فيفشل `examples/collatz_loop.nova` لأن أول رسم فيه هو جسم الحلقة. صارت تشغّل `main` إن وُجد وإلا الأول (المواصفة §10). وشمل التدقيق fuzzing للمحلل والمدقّق والمنفّذين (نحو 22 ألف طفرة، بلا انهيار سوى أخطاء NOVA)، ومقارنة الـbackendين على 840 تشغيلًا عشوائيًا (بلا فرق)، ومقارنة الإحصاءات بـNumPy/SciPy على 800 حالة (بلا اختلاف).

**سجل التغييرات — 2026-12-23 (المرحلة 7):** أُضيفت ميزانية الذاكرة `max_cells` (`--max-cells N`) للمفسّر: خلايا نتائج العقد، تفشل مغلقةً، وهي عدد مجرّد لا بايتات.

**سجل التغييرات — 2026-12-23 (المسار S، فترات الثقة):** أُضيفت فترات bootstrap المئوية لأحجام الأثر: `core.stats.bootstrap_ci.corr` (إعادة سحب الأزواج) و`core.stats.bootstrap_ci.mean_diff` (إعادة سحب كل مجموعة). تبيّن حجم الأثر لا حقيقته، ولا تحلّ محل التأكيد على نصف التحقق.

**سجل التغييرات — 2026-12-23 (المسار S، مسح الرتب):** أُضيفت `core.stats.scan.spearman.r|p`: مسح عائلة المرشّحين بارتباط الرتب بالقواعد نفسها (حجم العائلة وحد العمل و`adjusted_only`).

**سجل التغييرات — 2026-12-23 (المسار S):** أُضيفت `core.f64a.rank` و`core.f64a.corr.spearman` و`core.stats.permutation_test.spearman` (ارتباط الرتب: متين أمام القيم الشاذة والعلاقات الرتيبة غير الخطية، ويُعدّ p خامًا في `adjusted_only`).

**سجل التغييرات — 2026-12-22:** أُضيفت خارطة الطريق الشاملة وملفات تدقيق المرحلة صفر وسجل القرارات ومصفوفة مقارنة اللغات. صُحح نموذج التهديد لنطاق `f64` في المتصفح وميزانيات التنفيذ، ووُحّدت حالة المرحلة صفر مع الأدلة الحالية، وأُضيف تحديث تدقيق يوثق ما تم فحصه وما لا يزال مفتوحاً ونتائج CI دون ادعاء اكتمال المرحلة. التدقيق الحالي فحص مركز وليس تدقيقاً أمنياً أو مراجعة شاملة لكل سطر. هذه تحديثات توثيقية وتخطيطية، ولا تعني تنفيذ المترجم أو المكتبات أو بيئة التطوير أو بروتوكول الوكلاء أو نظام الإثبات أو العتاد.

</div>

## Current limitations

- The NOVA Text grammar is a draft. It has no imports or user-defined operations; runtime control flow is limited to experimental `core.loop.fold` and `core.region.if`, and `repeat` is compile-time unrolling only.
- Receipts prove reproducibility only; optional experimental HMAC-SHA256 signing proves possession of a shared key, not authorship or truth. The Explorer receipt UI shows verification status but does not verify signed-receipt provenance. Effectful receipts are limited to `nova.receipt/0.3` `core.i32.trace` steps recorded as explicit trusted assumptions (the external effect is not reproduced or verified).
- A restricted experimental native AOT bootstrap exists for scalar `i32`/`bool` via generated C11 and the host C compiler. There is no general-purpose native compiler or selected permanent backend, stable ABI/FFI, cross-compilation, debug-symbol/source-map support, production runtime, secure sandbox, or hardware implementation.
- Effect and capability support is a first slice: one effect, no delegation, expiry, scoping, or resource model; capabilities are in-process Python objects, so the interpreter is still not a security boundary.
- The operation catalog and v0.1 semantics are drafts.
- No benchmark demonstrates that NOVA is faster, smaller, or more productive than existing alternatives.
- The interpreter is a reference prototype, not a security boundary.

<div dir="rtl" lang="ar">

- صياغة NOVA Text مسودة: بلا استيراد أو عمليات معرّفة من المستخدم؛ ويقتصر التحكم وقت التشغيل على `core.loop.fold` و`core.region.if` التجريبيين، و`repeat` فك تجميعي فقط.
- الإيصالات تثبت قابلية إعادة الإنتاج فقط؛ وتوقيع HMAC-SHA256 التجريبي الاختياري يثبت حيازة مفتاح مشترك لا التأليف أو الحقيقة. وتعرض واجهة Explorer حالة التحقق دون التحقق من نسبة الإيصال الموقّع. وتُسجَّل خطوات trace ذات الأثر في إيصالات `nova.receipt/0.3` كافتراضات صريحة من المضيف (لا يُعاد إنتاج الأثر الخارجي ولا التحقق منه).
- يوجد مسار AOT أصلي تجريبي محدود عبر C11 للجزء `i32`/`bool` فقط؛ ولا يوجد بعد مترجم أصلي عام أو ABI/FFI ثابت أو ترجمة عابرة للمنصات أو رموز تصحيح ومطابقة مصدرية أو بيئة تشغيل إنتاجية أو sandbox آمن أو تنفيذ عتادي.
- دعم الآثار والصلاحيات شريحة أولى: أثر واحد وبلا تفويض أو انتهاء أو نطاق؛ والمفسّر ليس حدًا أمنيًا.
- كتالوج العمليات ودلالات v0.1 مسودة.
- لا يوجد قياس يُظهر أن NOVA أسرع أو أصغر أو أكثر إنتاجية من البدائل.

</div>

The machine-readable feature manifest records the browser scalar-`f64` differential-test boundary: Python and JavaScript share exact bit-pattern checks from an 800-digit Decimal square-root oracle (140 vectors) and an exact-rational arithmetic oracle (169 input pairs covering add/sub/mul/div, all six comparisons, negation, and absolute value, including signed zero, subnormals, overflow, division by zero, and underflow sign). These are finite scalar differential checks, not an exhaustive proof over every binary64 input. The browser separately supports `f64[]` `len`, `get`, `sum`, `mean`, `min` and `max`; the focused array tests cover random and edge-value inputs. Remaining array operations and PRNG-dependent Track S statistical operations remain unsupported; deterministic categorical, p-adjust, confirmation, and split statistics are replayed as described above.

<div dir="rtl" lang="ar">

يوضح بيان الميزات الآلي حدود الاختبارات التفاضلية العددية في المتصفح: يتشارك Python وJavaScript فحوص أنماط البت من مرجع `Decimal` للجذر التربيعي بدقة 800 رقم (140 متجهًا) ومن مرجع كسري دقيق للحساب (169 زوج مدخلات يغطي الجمع والطرح والضرب والقسمة والمقارنات الست والنفي والقيمة المطلقة، بما يشمل الصفر بإشارتيه والأعداد تحت العادية والتجاوز والقسمة على صفر وإشارة النقص تحت حدود التمثيل). هذه فحوص تفاضلية محدودة وليست برهانًا شاملًا لكل مدخل binary64. ويدعم المتصفح بصورة منفصلة العمليات الأساسية على `f64[]`: `len` و`get` و`sum` و`mean` و`min` و`max`، وتغطيها اختبارات مركزة بقيم عشوائية وحدّية. تظل بقية عمليات المصفوفات والعمليات الإحصائية المعتمدة على PRNG في المسار S غير مدعومة؛ ويعيد المتصفح تشغيل fisher_exact وchi_square وp_adjust.bonferroni/bh وconfirm.bh وsplit.discovery/holdout.

</div>

Effect-order validation no longer builds a full transitive-ancestor bitset for every node. It propagates only the latest ancestor position per effect kind, reducing this analysis from quadratic ancestor storage to (O(V \times K + E \times K)), where (K) is the number of distinct effect kinds in the graph.

<div dir="rtl" lang="ar">

لم يعد التحقق من ترتيب الآثار يبني مجموعة بتّية كاملة لكل أسلاف كل عقدة. أصبح يمرر موضع أحدث سلف لكل نوع أثر فقط، ما يخفض تكلفة هذا التحليل من تخزين تربيعي للأسلاف إلى (O(V \times K + E \times K))، حيث (K) عدد أنواع الآثار المختلفة في الرسم.

</div>

The validator now has a scale regression test for a 25,000-node ordered effect chain, guarding the effect-order analysis against quadratic ancestor storage.

<div dir="rtl" lang="ar">

أضيف اختبار تحمّل للتحقق من سلسلة مرتبة تضم 25 ألف عقدة ذات أثر جانبي، لحماية تحليل ترتيب الآثار من تخزين الأسلاف بتكلفة تربيعية.

</div>


### Sandbox enforcement boundary

PR #683 adds nested-graph capability checks and a live interpreter `BudgetMeter` for per-node CPU steps, retained-result memory estimates, effect counts, and nested execution depth. Supplied grants are filtered against declared allow-listed authorities, and sandbox graph selection follows NOVA's `main`/first-graph default. Exact-head CI is pending. The meter is host accounting, not an OS-level memory or process sandbox.

## Documentation consistency follow-up

The language-influence notes now distinguish implemented graph-level runtime contracts and the existing narrow `trace.write` capability effect from future function proofs and file/network integrations. See [design influences](docs/design-influences.md).

<div dir="rtl" lang="ar">

**متابعة توحيد الوثائق**

تم تصحيح ملاحظات استلهام اللغات لتفصل بين عقود الرسم البياني المنفذة وقت التشغيل وأثر الصلاحية المحدود `trace.write`، وبين براهين الدوال وتكاملات الملفات والشبكات المستقبلية. راجع [ملاحظات التأثيرات التصميمية](docs/design-influences.md).

</div>

The scan implementation now rejects targets shorter than three rows before validating matrix shape or allocating per-column lists. This closes the zero-row / huge-column allocation path while matching the minimum sample size already enforced by the correlation primitive.

<div dir="rtl" lang="ar">

يرفض تنفيذ المسح الآن الهدف الذي يقل عن ثلاثة صفوف قبل فحص شكل المصفوفة أو تخصيص قوائم الأعمدة. يغلق هذا مسار تخصيص ذاكرة هائل عند صفر صفوف وعدد أعمدة ضخم، ويتوافق مع الحد الأدنى الموجود أصلاً في عملية الارتباط.

</div>

The Stage 0 audit records the empty correlation-scan allocation path and the three-row early guard in [AUDIT-BASELINE.md](docs/AUDIT-BASELINE.md#15-empty-correlation-scan-allocation--corrected).

<div dir="rtl" lang="ar">

يسجل تقرير تدقيق المرحلة صفر مسار تخصيص الذاكرة في المسح الفارغ والحماية المبكرة بحد الثلاثة صفوف في [تقرير التدقيق الأساسي](docs/AUDIT-BASELINE.md#15-empty-correlation-scan-allocation--corrected).

</div>

The baseline audit now uses the same explicit code-style complexity notation as FINDINGS.md.

<div dir="rtl" lang="ar">

يوحد تقرير التدقيق الأساسي الآن تنسيق تعبيرات التعقيد مع سجل النتائج.

</div>

The baseline audit now records the successful three-version CI run for the effect-order validator correction.

<div dir="rtl" lang="ar">

يسجل تقرير التدقيق الأساسي الآن نجاح CI على إصدارات Python الثلاثة لتصحيح مدقق ترتيب الآثار.

</div>

The effect-order scalability correction has now passed all three Python CI versions on commit `b5eb99b` ([run 51277999165](https://github.com/md1god/NOVA/actions/runs/51277999165)).

<div dir="rtl" lang="ar">

اجتاز تصحيح قابلية توسع ترتيب الآثار إصدارات Python الثلاثة في CI على الالتزام `b5eb99b` ([التشغيل 51277999165](https://github.com/md1god/NOVA/actions/runs/51277999165)).

</div>

The complexity notation in the engineering findings is formatted as code identifiers and asymptotic expressions, avoiding ambiguous plain parentheses.

<div dir="rtl" lang="ar">

تم تنسيق تعبيرات التعقيد في سجل النتائج بصيغة شيفرة واضحة لتجنب ظهورها كأقواس نصية عادية.

</div>

The empty-scan allocation issue and its early-rejection fix are recorded in [FINDINGS.md](FINDINGS.md#empty-correlation-scan-allocation--تخصيص-ذاكرة-المسح-الفارغ).

<div dir="rtl" lang="ar">

تم تسجيل مشكلة تخصيص الذاكرة في المسح الفارغ وإصلاح الرفض المبكر في [سجل النتائج](FINDINGS.md#empty-correlation-scan-allocation--تخصيص-ذاكرة-المسح-الفارغ).

</div>

A regression test now covers the empty-target scan edge case with the maximum `i32` column count, ensuring invalid scans are rejected before any column allocation.

<div dir="rtl" lang="ar">

أضيف اختبار انحدار لحالة هدف فارغ مع أكبر عدد أعمدة من نوع `i32`، لضمان رفض المسح غير الصالح قبل إنشاء الأعمدة أو تخصيص الذاكرة.

</div>

The Stage 0 audit now records the validator scalability correction and its regression-test evidence in [AUDIT-BASELINE.md](docs/AUDIT-BASELINE.md#14-validator-ancestor-memory-complexity--corrected).

<div dir="rtl" lang="ar">

يسجل تقرير تدقيق المرحلة صفر الآن تصحيح قابلية توسع المدقق وأدلة اختبار الانحدار في [تقرير التدقيق الأساسي](docs/AUDIT-BASELINE.md#14-validator-ancestor-memory-complexity--corrected).

</div>

The effect-order validator's quadratic ancestor storage was replaced with per-effect latest-ancestor propagation. A 25,000-node ordered-chain regression test covers the path; see [FINDINGS.md](FINDINGS.md#validator-scalability--قابلية-توسع-المدقق).

<div dir="rtl" lang="ar">

تم استبدال تخزين الأسلاف التربيعي في مدقق ترتيب الآثار بتمرير أحدث سلف لكل نوع أثر. ويغطي اختبار انحدار سلسلة مرتبة من 25 ألف عقدة هذا المسار؛ راجع [سجل النتائج](FINDINGS.md#validator-scalability--قابلية-توسع-المدقق).

</div>

Loop validation now rejects any body node whose result is not scalar `bool`, `i32`, `i64`, or `f64`. This prevents array and resampling operations from bypassing the outer loop's per-node `max_work` estimate.

<div dir="rtl" lang="ar">

يرفض مدقق الحلقات الآن أي عقدة في جسم الحلقة لا تنتج قيمة مفردة من `bool` أو `i32` أو `i64` أو `f64`. يمنع ذلك عمليات المصفوفات وإعادة المعاينة من تجاوز تقدير `max_work` الخارجي للحلقة.

</div>

The baseline audit now records why scalar-only loop bodies are necessary for the current work-budget model and marks CI verification as pending.

<div dir="rtl" lang="ar">

يسجل تقرير التدقيق الأساسي الآن سبب ضرورة قصر أجسام الحلقات على القيم المفردة في نموذج ميزانية العمل الحالي، ويحدد أن التحقق عبر CI ما زال معلقاً.

</div>

The baseline audit now records the malformed graph-name failure mode and the string-only lookup correction; CI was pending when this historical note was recorded.

<div dir="rtl" lang="ar">

يسجل تقرير التدقيق الأساسي الآن سبب فشل أسماء الرسوم المعطوبة وتصحيح قصر خريطة البحث على الأسماء النصية؛ وكان CI ما يزال معلقاً وقت تسجيل هذه الملاحظة.

</div>

The malformed graph-name validation issue and its regression test are recorded in [FINDINGS.md](FINDINGS.md#unhashable-graph-names--أسماء-رسوم-غير-قابلة-للتجزئة); CI was pending when this historical note was recorded.

<div dir="rtl" lang="ar">

تم تسجيل مشكلة أسماء الرسوم المعطوبة واختبار الانحدار الخاص بها في [سجل النتائج](FINDINGS.md#unhashable-graph-names--أسماء-رسوم-غير-قابلة-للتجزئة)؛ وكان CI ما يزال معلقاً وقت تسجيل هذه الملاحظة.

</div>

The validator now builds its body-graph lookup only from string graph names; malformed list/object names proceed to the normal NOVA name validation instead of raising an unhandled Python exception.

<div dir="rtl" lang="ar">

يبني المدقق خريطة الرسوم المستخدمة كأجسام للحلقات من الأسماء النصية فقط؛ أما الأسماء المعطوبة كالقوائم والكائنات فتصل إلى فحص الاسم المعتاد وتُرفض برسالة NOVA واضحة.

</div>

A malformed graph-name regression test now checks that list/object names are rejected as NOVA validation errors rather than leaking Python `TypeError`.

<div dir="rtl" lang="ar">

أضيف اختبار لاسم الرسم البياني المعطوب، ليتأكد من رفض أسماء القوائم والكائنات برسالة تحقق من NOVA بدلاً من تسريب `TypeError` من Python.

</div>

The Stage 0 audit now specifies that repeat work units include block visits, actual iterations, and lines scanned while locating block boundaries.

<div dir="rtl" lang="ar">

يوضح تقرير تدقيق المرحلة صفر الآن أن وحدات عمل `repeat` تشمل زيارات الكتل والدورات الفعلية والأسطر التي تُفحص لتحديد نهايات الكتل.

</div>

The Stage 0 audit now records the one-million repeat-expansion work-unit limit, including zero-range block visits.

<div dir="rtl" lang="ar">

يسجل تقرير تدقيق المرحلة صفر الآن حد المليون وحدة لعمل توسعة `repeat`، بما يشمل زيارات الكتل ذات المدى الصفري.

</div>

 for NOVA Text repeat expansion; its CI verification was pending when this historical note was recorded.

<div dir="rtl" lang="ar">

يسجل تقرير تدقيق المرحلة صفر الآن الحد المستقل لإجمالي دورات توسعة `repeat` في NOVA Text؛ وكان التحقق عبر CI معلقاً وقت تسجيل هذه الملاحظة.

</div>

The repeat-expansion finding now includes block-boundary scanning in its work accounting; tests cover nested zero-range blocks and repeatedly scanned empty bodies.

<div dir="rtl" lang="ar">

يشمل سجل مشكلة توسعة `repeat` الآن مسح حدود الكتل ضمن حساب العمل؛ وتغطي الاختبارات الكتل ذات المدى الصفري والأجسام الفارغة التي يعاد فحصها.

</div>

A third parser test covers repeated scanning of a large empty repeat body, ensuring the work cap includes block-boundary scans rather than counting only loop visits.

<div dir="rtl" lang="ar">

أضيف اختبار ثالث لتكرار فحص جسم كبير وفارغ لكتلة `repeat`، لضمان أن حد العمل يحتسب مسح حدود الكتل أيضاً، لا زيارات الحلقات فقط.

</div>

A second parser test covers zero-range repeat blocks repeatedly encountered inside an outer loop; these visits must count toward the expansion-work cap even though they execute zero iterations.

<div dir="rtl" lang="ar">

أضيف اختبار ثانٍ لكتل `repeat` ذات المدى الصفري التي تتكرر مواجهتها داخل حلقة خارجية؛ ويجب احتساب مرات فحص هذه الكتل ضمن حد عمل التوسيع رغم أنها لا تنفذ دورات داخلية.

</div>

The repeat-expansion finding now clarifies that the one-million-unit cap counts both repeat-block visits and actual iterations, including zero-range blocks revisited by outer loops.

<div dir="rtl" lang="ar">

يوضح سجل مشكلة توسعة `repeat` الآن أن حد المليون وحدة يحتسب زيارات كتل التكرار والدورات الفعلية معاً، بما فيها الكتل ذات المدى الصفري التي يعاد الوصول إليها من حلقة خارجية.

</div>

The empty nested-repeat work issue and the new one-million total-work guard are recorded in [FINDINGS.md](FINDINGS.md#empty-nested-repeat-expansion-work--كلفة-توسعة-repeat-الفارغة).

<div dir="rtl" lang="ar">

تم تسجيل مشكلة كلفة التكرارات الفارغة المتداخلة وحدّ المليون دورة الجديد في [سجل النتائج](FINDINGS.md#empty-nested-repeat-expansion-work--كلفة-توسعة-repeat-الفارغة).

</div>

The NOVA Text expander now enforces a separate total-work limit of 1,000,000 units across all repeat blocks. It counts each block visit, every actual iteration, and every source line scanned while finding a block boundary, so zero-range nested blocks and repeatedly rescanned empty bodies cannot evade the budget. The existing 250,000 emitted-line limit and nesting-depth limit remain separate.

<div dir="rtl" lang="ar">

يفرض موسّع NOVA Text الآن حداً مستقلاً لإجمالي عمل التوسيع مقداره مليون وحدة عبر جميع كتل `repeat`. ويحتسب زيارة كل كتلة وكل دورة فعلية وكل سطر يُفحص لتحديد نهاية الكتلة، حتى لا تتجاوز الكتل ذات المدى الصفري أو الأجسام الفارغة التي يعاد فحصها الميزانية. ويظل حدا 250 ألف سطر ناتج وعمق التداخل مستقلين.

</div>

 across all repeat blocks. It counts both each block visit and each actual iteration, so zero-range nested blocks cannot evade the budget. The existing 250,000 emitted-line limit and nesting-depth limit remain separate.

<div dir="rtl" lang="ar">

يفرض موسّع NOVA Text الآن حداً مستقلاً لإجمالي عمل التوسيع مقداره مليون وحدة عبر جميع كتل `repeat`. ويحتسب زيارة كل كتلة وكل دورة فعلية، حتى لا تتجاوز الكتل المتداخلة ذات المدى الصفري الميزانية. ويظل حدا 250 ألف سطر ناتج وعمق التداخل مستقلين.

</div>

 across all repeat blocks, in addition to the existing expanded-line and nesting-depth limits. Empty nested blocks can no longer evade the expansion budget.

<div dir="rtl" lang="ar">

يفرض موسّع NOVA Text الآن حداً مستقلاً لإجمالي التكرارات مقداره مليون دورة عبر جميع كتل `repeat`، إضافة إلى حدي الأسطر الناتجة وعمق التداخل الموجودين. لم تعد الكتل الفارغة المتداخلة قادرة على تجاوز ميزانية التوسيع.

</div>

 across all repeat blocks, in addition to the existing expanded-line and nesting-depth limits. Empty nested blocks can no longer evade the expansion budget.

<div dir="rtl" lang="ar">

يفرض موسّع NOVA Text الآن حداً مستقلاً لإجمالي التكرارات مقداره 250 ألف دورة عبر جميع كتل `repeat`، إضافة إلى حدي الأسطر الناتجة وعمق التداخل الموجودين. لم تعد الكتل الفارغة المتداخلة قادرة على تجاوز ميزانية التوسيع.

</div>

The nested-empty-block test now exceeds the separate one-million-iteration budget, while leaving the existing 250,000-line expansion limit independent.

<div dir="rtl" lang="ar">

يتجاوز اختبار الكتل الفارغة المتداخلة الآن حد المليون دورة المستقل، مع إبقاء حد 250 ألف سطر موسّع منفصلاً.

</div>

A parser regression test now covers deeply repeated empty blocks, where expanded line count alone previously failed to bound the work spent iterating.

<div dir="rtl" lang="ar">

أضيف اختبار لمحلّل اللغة يغطي كتل `repeat` الفارغة المتداخلة، التي لم يكن حد الأسطر الناتجة وحده يقيّد كلفة تكرارها.

</div>

The loop-budget undercount and scalar-only validation correction are recorded in the engineering findings ledger; CI was still pending when this historical note was recorded.

<div dir="rtl" lang="ar">

تم تسجيل نقص حساب ميزانية الحلقات وتصحيح قصر أجسامها على القيم المفردة في سجل النتائج الهندسية؛ وكان CI ما يزال معلقاً وقت تسجيل هذه الملاحظة.

</div>

The machine-readable `control.loop-fold` feature record now includes the scalar-only body rule and its budget-accounting rationale.

<div dir="rtl" lang="ar">

يتضمن سجل ميزة `control.loop-fold` في بيان الميزات الآلي الآن قاعدة القيم المفردة داخل جسم الحلقة وسببها المتعلق بحساب ميزانية العمل.

</div>

The detailed type/operation matrix now separates the implemented bounded scalar loop extension from general branches, functions, and unbounded loops, which remain unimplemented.

<div dir="rtl" lang="ar">

تفصل مصفوفة الأنواع والعمليات الآن بين امتداد الحلقات العددية المحدودة المنفذ وبين الفروع العامة والدوال والحلقات غير المحدودة التي لم تُنفذ بعد.

</div>

The threat model now distinguishes the browser's fixed loop-replay cap from the interpreter's optional caller-supplied budgets, and records the separate BigInt i64 implementation.

<div dir="rtl" lang="ar">

يميز نموذج التهديد الآن بين سقف إعادة تشغيل الحلقات الثابت في المتصفح وميزانيات التنفيذ الاختيارية في المفسر، ويسجل تنفيذ i64 المستقل باستخدام BigInt.

</div>

The draft Core specification now records the experimental i64 operation set and the browser verifier's bounded-loop replay ceiling, while keeping both extensions explicitly non-frozen.

<div dir="rtl" lang="ar">

تسجل مسودة مواصفة Core الآن مجموعة عمليات i64 التجريبية وسقف إعادة تشغيل الحلقات في متحقق المتصفح، مع إبقاء الامتدادين غير معتمدين نهائياً.

</div>

The `src/nova/int64.py` module header no longer says browser i64 is unsupported; it now describes the independent BigInt verifier and its differential test coverage.

<div dir="rtl" lang="ar">

لم يعد رأس ملف `src/nova/int64.py` يصف دعم المتصفح لـi64 بأنه غير موجود؛ بل يوضح الآن منفذ BigInt المستقل واختباراته التفاضلية.

</div>

The detailed operation matrix now records the BigInt browser implementation for `i64` and the bounded browser loop replay ceiling.

<div dir="rtl" lang="ar">

تسجل مصفوفة العمليات التفصيلية الآن تنفيذ `i64` باستخدام BigInt في المتصفح، وحد إعادة تشغيل الحلقات المحدودة فيه.

</div>

The support matrix now lists browser `i64` support and bounded loop replay, including the browser's fixed 5,000,000 body-node evaluation cap.

<div dir="rtl" lang="ar">

تسجل مصفوفة الدعم الآن دعم المتصفح لـ`i64` والحلقات المحدودة، مع توضيح سقف المتصفح الثابت البالغ 5 ملايين تقييم لعقد جسم الحلقة.

</div>

The feature-status manifest now reflects the merged browser implementation: checked `i64` operations/casts and bounded scalar loops are supported, with a fixed 5,000,000 body-node replay ceiling for loops.

<div dir="rtl" lang="ar">

يعكس بيان حالة الميزات الآن دعم المتصفح المدمج: عمليات وتحويلات `i64` والحلقات العددية المحدودة، مع سقف ثابت قدره 5 ملايين تقييم لعقد جسم الحلقة.

</div>

The browser `i64` test suite now also differentially verifies all six comparisons and both explicit casts, not just arithmetic and overflow.

<div dir="rtl" lang="ar">

تغطي اختبارات `i64` في المتصفح الآن المقارنات الست والتحويلين الصريحين بالمقارنة مع Python، وليس الحسابات وتجاوز السعة فقط.

</div>

The support matrix was later corrected to list `core.loop.fold` as supported in the browser verifier with its 5,000,000 body-node replay cap (an earlier matrix entry had marked it unsupported).

<div dir="rtl" lang="ar">

صُحّحت مصفوفة الدعم لاحقًا لتسجل `core.loop.fold` مدعومًا في متحقق المتصفح مع سقف 5,000,000 تقييم لعقد جسم الحلقة (بعد أن كان إدخال سابق يسجله غير مدعوم).

</div>

The threat model now states the loop-body restriction that prevents array and resampling costs from bypassing the reference interpreter's loop work estimate.

<div dir="rtl" lang="ar">

يوضح نموذج التهديد الآن قيد جسم الحلقة الذي يمنع تكاليف المصفوفات وإعادة المعاينة من تجاوز تقدير ميزانية العمل في المفسر المرجعي.

</div>

The draft Core specification now documents the existing `core.loop.fold` extension and its scalar-only body restriction, including why this is required for meaningful interpreter work-budget accounting. It remains explicitly experimental and not a frozen Core v0.1 guarantee.

<div dir="rtl" lang="ar">

توثق مسودة مواصفة Core الآن امتداد `core.loop.fold` الموجود وحدوده، بما في ذلك قصر جسم الحلقة على القيم المفردة وسبب ذلك في حساب ميزانية العمل. ويظل الامتداد تجريبياً وغير معتمد كضمان نهائي في Core v0.1.

</div>

A loop-budget regression test now verifies that array-valued nodes cannot be hidden inside loop bodies, where their variable work would otherwise bypass the outer `max_work` accounting.

<div dir="rtl" lang="ar">

أضيف اختبار لميزانية الحلقات يتحقق من منع القيم المصفوفية داخل جسم الحلقة، حيث كانت تكلفتها المتغيرة ستتجاوز حساب `max_work` الخارجي.

</div>

The Arabic roadmap now records the same historical correction evidence; the empty-scan guard and later validator fixes were subsequently CI-verified in run 51290353358.

<div dir="rtl" lang="ar">

تحمل الخارطة العربية الدليل نفسه في سجل التغييرات التاريخي؛ وقد اجتاز تصحيح المسح الفارغ وإصلاحات المدقق اللاحقة CI في التشغيل 51290353358.

</div>

The English roadmap's earlier note that the empty-scan guard was pending CI is historical; the correction subsequently passed the full Python matrix in run 51290353358.

<div dir="rtl" lang="ar">

تسجل الخارطة الإنجليزية الآن اجتياز تصحيح ترتيب الآثار لـCI على `b5eb99b`، بينما ما زالت حماية المسح الفارغ تنتظر CI.

</div>

The English roadmap checklist now accurately distinguishes the existing feature-status JSON snapshot from the still-unimplemented automation that would generate it from code and conformance evidence.

<div dir="rtl" lang="ar">

توضح قائمة الخارطة الإنجليزية الآن الفرق بين وجود ملف JSON لحالة الميزات بالفعل وبين أتمتة توليده من الشيفرة وأدلة المطابقة، وهي المهمة التي لم تُنفذ بعد.

</div>

Historical synchronization note: the baseline and pending-CI references in this earlier change log have been superseded. The per-commit baseline recorded at that earlier point was `99139b9` ([run 51419766871](https://github.com/md1god/NOVA/actions/runs/51419766871)); see the Stage 0 status below. The existing feature-status manifest is present; automating its generation remains open.

<div dir="rtl" lang="ar">

ملاحظة تاريخية: أرقام خط الأساس وحالات انتظار CI في هذا السجل الأقدم تم تجاوزها. خط الأساس لكل التزام المسجل آنذاك هو `99139b9` ([التشغيل 51419766871](https://github.com/md1god/NOVA/actions/runs/51419766871))؛ راجع حالة المرحلة صفر أدناه. ملف حالة الميزات موجود بالفعل، وما زالت أتمتة توليده مهمة مفتوحة.

</div>

The machine-readable feature-status snapshot date has been refreshed to 2026-12-29. It remains a checked-in snapshot rather than an automatically generated report; its entries describe the documented feature boundary, not proof that every planned capability is implemented.

<div dir="rtl" lang="ar">

تم تحديث تاريخ لقطة بيان حالة الميزات الآلي إلى 2026-12-29. تظل اللقطة ملفًا ثابتًا داخل المستودع وليست تقريرًا يُولَّد تلقائيًا؛ وهي تصف حدود الميزات الموثقة ولا تثبت تنفيذ كل القدرات المخطط لها.

</div>

At that earlier checkpoint, the English universal roadmap was synchronized with the Arabic Stage 0 status: the Git tree inventory at that time was recorded, content review remained partial, and the code/test baseline recorded then passed in [run 51419766871](https://github.com/md1god/NOVA/actions/runs/51419766871). See [the universal roadmap](docs/ROADMAP-UNIVERSAL.md).

<div dir="rtl" lang="ar">

عند تلك النقطة السابقة، تمت مزامنة الخارطة الشاملة الإنجليزية مع حالة المرحلة صفر العربية: سُجل حصر شجرة Git حينها، وظلت مراجعة المحتوى جزئية، واجتاز خط أساس الكود والاختبارات المسجل آنذاك التشغيل [51419766871](https://github.com/md1god/NOVA/actions/runs/51419766871). راجع [الخارطة الشاملة](docs/ROADMAP-UNIVERSAL.md).

</div>

The repeat-expansion regression fixtures now contain real multiline NOVA Text input. A source review caught over-escaped newline sequences that would have tested malformed single-line text instead of the intended nested-repeat work limits.

<div dir="rtl" lang="ar">

تم إصلاح سلاسل اختبارات توسعة repeat لتحتوي على أسطر NOVA Text فعلية. كشف تدقيق الشيفرة أن محارف الأسطر كانت مهروبة مرتين، ما كان سيختبر نصاً أحادي السطر غير صالح بدلاً من حدود عمل الحلقات المتداخلة المقصودة.

</div>

The Stage 0 audit now records the repeat-test fixture correction and its pending CI status in [AUDIT-BASELINE.md](docs/AUDIT-BASELINE.md#19-repeat-regression-fixture-newline-escaping--corrected-ci-verified).

<div dir="rtl" lang="ar">

يسجل تقرير تدقيق المرحلة صفر الآن تصحيح أسطر اختبارات `repeat` وحالة CI المعلقة في [تقرير التدقيق الأساسي](docs/AUDIT-BASELINE.md#19-repeat-regression-fixture-newline-escaping--corrected-ci-verified).

</div>

The browser i64 comparison/cast regression now constructs real multiline NOVA Text programs; a double-escaped fixture was corrected during source review.

<div dir="rtl" lang="ar">

أُصلح اختبار مقارنات وتحويلات `i64` في المتصفح ليبني برامج NOVA متعددة الأسطر فعلياً، بعد اكتشاف تهريب مزدوج لمحارف الأسطر في نص الاختبار.

</div>

The browser i64 comparison/cast fixture correction and the cross-suite scan for other double-escaped newline fixtures are recorded in [AUDIT-BASELINE.md](docs/AUDIT-BASELINE.md#20-browser-i64-comparisoncast-fixture-newline-escaping--corrected-ci-verified).

<div dir="rtl" lang="ar">

تم تسجيل تصحيح اختبار مقارنات وتحويلات `i64` وفحص بقية الاختبارات بحثاً عن تهريب مزدوج لمحارف الأسطر في [تقرير التدقيق الأساسي](docs/AUDIT-BASELINE.md#20-browser-i64-comparisoncast-fixture-newline-escaping--corrected-ci-verified).

</div>

The Arabic universal roadmap now records the bounded-loop, NOVA Text repeat-work, malformed graph-name, browser i64/loop, and regression-fixture corrections; their full CI verification was pending when this historical note was recorded. See [the Arabic roadmap](docs/ROADMAP-UNIVERSAL.ar.md).

<div dir="rtl" lang="ar">

تسجل الخارطة العربية الآن تصحيحات ميزانية الحلقات وتوسعة `repeat` وأسماء الرسوم ومتحقق المتصفح واختبارات الأسطر؛ وكان التحقق الكامل عبر CI معلقاً وقت تسجيل هذه الملاحظة. راجع [الخارطة العربية](docs/ROADMAP-UNIVERSAL.ar.md).

</div>

The English universal roadmap now records the bounded-loop, NOVA Text repeat-work, malformed graph-name, browser i64/loop, and regression-fixture corrections; full CI verification was pending when this historical note was recorded. See [the English roadmap](docs/ROADMAP-UNIVERSAL.md).

<div dir="rtl" lang="ar">

تسجل الخارطة الإنجليزية الآن تصحيحات ميزانية الحلقات وتوسعة `repeat` وأسماء الرسوم ومتحقق المتصفح واختبارات الأسطر؛ وكان التحقق الكامل عبر CI معلقاً وقت تسجيل هذه الملاحظة. راجع [الخارطة الإنجليزية](docs/ROADMAP-UNIVERSAL.md).

</div>

The validator now checks `max_graphs` before constructing its graph-name index. The index is still built only after the module passes the configured count limit.

<div dir="rtl" lang="ar">

يفحص المدقق الآن حد `max_graphs` قبل إنشاء فهرس أسماء الرسوم؛ ولا ينشئ الفهرس إلا بعد اجتياز الوحدة للحد المحدد.

</div>

A hostile-input regression now ensures the graph-count limit is checked before building the graph-name index, preventing over-limit modules from triggering avoidable indexing work.

<div dir="rtl" lang="ar">

أضيف اختبار للمدخلات العدائية يضمن فحص حد عدد الرسوم قبل إنشاء فهرس أسمائها، لمنع تنفيذ عمل فهرسة غير ضروري على وحدات تتجاوز الحد.

</div>

The graph-count preflight finding and regression test are recorded in [FINDINGS.md](FINDINGS.md#graph-count-limit-checked-after-graph-name-indexing--فحص-حد-الرسوم-بعد-فهرسة-الأسماء).

<div dir="rtl" lang="ar">

تم تسجيل فحص حد عدد الرسوم قبل الفهرسة واختبار الانحدار في [سجل النتائج](FINDINGS.md#graph-count-limit-checked-after-graph-name-indexing--فحص-حد-الرسوم-بعد-فهرسة-الأسماء).

</div>

The Stage 0 baseline audit now records the `max_graphs` preflight correction and its regression evidence in [AUDIT-BASELINE.md](docs/AUDIT-BASELINE.md#21-graph-count-limit-preflight--corrected-ci-verified).

<div dir="rtl" lang="ar">

يسجل تقرير تدقيق المرحلة صفر الآن تصحيح الفحص المسبق لحد `max_graphs` ودليل اختبار الانحدار في [تقرير التدقيق الأساسي](docs/AUDIT-BASELINE.md#21-graph-count-limit-preflight--corrected-ci-verified).

</div>

The Arabic roadmap checklist now includes the graph-count preflight fix and its hostile-input regression test; CI was pending when this historical note was recorded. See [the Arabic roadmap](docs/ROADMAP-UNIVERSAL.ar.md).

<div dir="rtl" lang="ar">

أضيف إلى قائمة الخارطة العربية تصحيح الفحص المسبق لعدد الرسوم واختبار المدخلات العدائية؛ وكان CI ما يزال معلقاً وقت تسجيل هذه الملاحظة. راجع [الخارطة العربية](docs/ROADMAP-UNIVERSAL.ar.md).

</div>

The English roadmap checklist now includes the graph-count preflight fix and its hostile-input regression test; CI was pending when this historical note was recorded. See [the English roadmap](docs/ROADMAP-UNIVERSAL.md).

<div dir="rtl" lang="ar">

أضيف إلى قائمة الخارطة الإنجليزية تصحيح الفحص المسبق لعدد الرسوم واختبار المدخلات العدائية؛ وكان CI ما يزال معلقاً وقت تسجيل هذه الملاحظة. راجع [الخارطة الإنجليزية](docs/ROADMAP-UNIVERSAL.md).

</div>

The expansion-bomb regression now checks the actual bounded-work diagnostic (`repeat expansion exceeds ... work units`) emitted by the parser, rather than the older expanded-line-limit wording.

<div dir="rtl" lang="ar">

أصبح اختبار تضخم `repeat` يتحقق من رسالة حد العمل الفعلية التي يصدرها المحلل (`repeat expansion exceeds ... work units`) بدلاً من رسالة حد عدد الأسطر القديمة.

</div>

GitHub Actions validation runs on pushes and pull requests that change code, tests, examples, configuration, or workflow files; Markdown-only and `docs/**` changes are ignored. The per-ref concurrency group cancels superseded test runs. The temporary stale-run drain completed on 2026-12-23 and cancelled 37 queued or running NOVA test runs. The current workflow runs the Python 3.10/3.12/3.13 test matrix, interpreter/Python/WASM conformance, Ubuntu x64/ARM64 numeric oracle jobs, and deploys Pages only after both required jobs pass. macOS ARM64 is isolated in a scheduled/manual workflow. All five `actions/checkout` steps now set `persist-credentials: false`; the Dependabot cleaner receives its API token explicitly as `GITHUB_TOKEN` and does not need authenticated Git operations. The Pages artifact name includes both `github.run_id` and `github.run_attempt`, and the same value is passed to `deploy-pages`, so a rerun cannot create ambiguous same-name Pages artifacts in one workflow run. At the time of this update (2026-12-23), the latest per-commit code/test run [51604581069](https://github.com/md1god/NOVA/actions/runs/51604581069) had passed all six jobs on `ff92ac8`; the separate security/quality audit [51604581628](https://github.com/md1god/NOVA/actions/runs/51604581628) had also passed.

<div dir="rtl" lang="ar">

تعمل اختبارات GitHub Actions تلقائيًا عند الدفع أو طلبات الدمج التي تغيّر الشيفرة أو الاختبارات أو الأمثلة أو الإعدادات أو ملفات Workflow؛ أما تغييرات Markdown وحدها ومجلد `docs/**` فتُستثنى. تستخدم الاختبارات مجموعة تزامن لكل مرجع لإلغاء التشغيلات التي استُبدلت بتشغيل أحدث. اكتملت عملية تصريف التشغيلات القديمة مؤقتًا في 2026-12-23 وألغت 37 تشغيلًا لاختبارات NOVA كانت في الانتظار أو قيد التنفيذ. أُعيد تفعيل مصفوفة Python 3.10/3.12/3.13 التلقائية؛ ولا تُعد أحدث نسخة متحققة إلا بعد اجتياز المصفوفة. ويحمل Artifact النشر اسمًا يضم `github.run_id` و`github.run_attempt`، ويُمرّر الاسم نفسه إلى `deploy-pages`، حتى لا تُنشئ إعادة المحاولة ملفات Pages متعددة بالاسم نفسه داخل التشغيل الواحد.

</div>

Merged-branch cleanup no longer runs on every push to `main`. It now runs only when a pull request is closed and merged (or when manually dispatched), so documentation commits and ordinary pushes cannot trigger that maintenance workflow.

<div dir="rtl" lang="ar">

لم يعد تنظيف فروع طلبات الدمج يعمل مع كل تحديث لفرع `main`. أصبح يعمل فقط عند إغلاق طلب دمج بعد دمجه، أو عند تشغيله يدويًا؛ لذلك لا تؤدي تحديثات الوثائق أو التحديثات العادية إلى تشغيل مهمة الصيانة هذه.

</div>

The recent GitHub Actions failure burst was traced to tests committed before their matching fixes and to incorrect repeat-test fixtures/diagnostic expectations. The causes, affected run IDs, corrections, and workflow policy are documented in [AUDIT-BASELINE.md](docs/AUDIT-BASELINE.md#22-github-actions-failure-burst-and-trigger-correction--latest-ci-verified).

<div dir="rtl" lang="ar">

تبيّن أن موجة فشل GitHub Actions الأخيرة نتجت عن اختبارات سُجلت قبل إصلاحاتها، وعن أخطاء في عينات اختبارات `repeat` وتوقع رسائلها. أسباب الفشل وأرقام التشغيلات والإصلاحات وسياسة Workflow موثقة في [تقرير التدقيق الأساسي](docs/AUDIT-BASELINE.md#22-github-actions-failure-burst-and-trigger-correction--latest-ci-verified).

</div>

## Stage 0 verification status

As of 2026-12-23, the latest fully green per-commit `main` CI baseline was commit `ff92ac8` ([run 51604581069](https://github.com/md1god/NOVA/actions/runs/51604581069)). Python 3.10, 3.12, and 3.13 each passed all 427 unit tests; interpreter and Python conformance each passed 129/129 cases; the WASM backend passed 93/129 supported cases, with 36 explicitly skipped as unsupported and zero failures. Both independent scalar `f64` oracle jobs passed on Ubuntu x64 and Ubuntu ARM64, including the 140-vector 800-digit Decimal square-root oracle and the 169-pair exact-rational arithmetic oracle (2,028 JavaScript checks). GitHub Pages deployment completed successfully at [md1god.github.io/NOVA](https://md1god.github.io/NOVA/). The separate security/quality audit [run 51604581628](https://github.com/md1god/NOVA/actions/runs/51604581628) also completed successfully. macOS ARM64 remains in a scheduled/manual workflow. Stage 0 remains open because repository content review, cross-document reconciliation, and project policies are not complete.

<div dir="rtl" lang="ar">

**حالة التحقق في المرحلة صفر**

حتى 2026-12-23، كان أحدث خط أساس ناجح بالكامل لاختبارات `main` لكل التزام هو `ff92ac8` ([التشغيل 51604581069](https://github.com/md1god/NOVA/actions/runs/51604581069)). اجتازت إصدارات Python 3.10 و3.12 و3.13 عدد 427 اختبارًا لكل إصدار؛ واجتاز المفسّر وPython backend المطابقة في 129/129 حالة لكل منهما؛ واجتاز WASM عدد 93 من 129 حالة مدعومة، مع تخطي 36 حالة معلنة صراحةً على أنها غير مدعومة، وصفر إخفاقات. كما اجتاز مرجعا `f64` المستقلان على Ubuntu x64 وUbuntu ARM64: مرجع الجذر التربيعي `Decimal` بدقة 800 رقم و140 متجهًا، والمرجع الكسري الدقيق لـ169 زوج مدخلات مع 2028 فحص JavaScript. واكتمل نشر GitHub Pages بنجاح على [md1god.github.io/NOVA](https://md1god.github.io/NOVA/). واكتمل أيضًا فحص الأمان والجودة المنفصل [51604581628](https://github.com/md1god/NOVA/actions/runs/51604581628) بنجاح. تظل macOS ARM64 ضمن Workflow مجدول/يدوي منفصل. تظل المرحلة صفر مفتوحة لأن مراجعة محتوى المستودع وتوحيد الوثائق وسياسات المشروع لم تكتمل.

</div>

Loop-body output references are now checked for type, producer existence, and the required `.value` output shape before dereferencing them, so malformed loop graphs fail with `NovaError` rather than leaking `KeyError` or `AttributeError`.

<div dir="rtl" lang="ar">

تُفحص الآن مراجع مخرجات جسم الحلقة من حيث النوع ووجود العقدة المنتجة وصيغة المخرج الإلزامية `.value` قبل الوصول إليها؛ لذلك تُرفض الرسوم المشوهة بخطأ `NovaError` بدل تسريب `KeyError` أو `AttributeError`.

</div>

Regression coverage now includes missing loop-body producers, non-string references, and references to unsupported output ports; the fixture syntax was checked and corrected before the new run.

<div dir="rtl" lang="ar">

أضيفت اختبارات انحدار لمراجع جسم الحلقة التي تشير إلى عقد منتجة غير موجودة، أو قيم ليست نصوصًا، أو منافذ مخرجات غير مدعومة.

</div>

Loop-body validation now checks the body graph, node list, node objects, output maps, and output map type before inspecting nested structure, ensuring malformed input is rejected through NOVA's validation error path.

<div dir="rtl" lang="ar">

يفحص مدقق الحلقات الآن بنية رسم الجسم وقائمة العقد وكائنات العقد وخرائط المخرجات ونوع خريطة المخرجات قبل فحص التفاصيل الداخلية؛ وبذلك تُرفض المدخلات المشوهة عبر مسار أخطاء التحقق الخاص بـNOVA.

</div>

Additional regression cases exercise non-object loop-body nodes, missing node output maps, and non-object body output maps.

<div dir="rtl" lang="ar">

تغطي اختبارات الانحدار الإضافية عقد جسم الحلقة غير الكائنية، وخرائط مخرجات العقد المفقودة، وخرائط مخرجات الجسم ذات النوع غير الصحيح.

</div>

The browser receipt verifier now rejects malformed loop-body output references (including non-`value` ports and missing producers) instead of accepting a receipt that the Python validator rejects.

<div dir="rtl" lang="ar">

يرفض الآن مدقق الإيصالات في المتصفح مراجع مخرجات جسم الحلقة المشوهة، بما فيها منافذ غير `value` أو العقد المنتجة غير الموجودة، بدلاً من قبول إيصال يرفضه مدقق Python.

</div>

A forged-receipt regression test now changes a valid loop body's `continue` reference to a nonexistent output port and requires the browser verifier to return `failed`.

<div dir="rtl" lang="ar">

أضيف اختبار إيصال مزور يغيّر مرجع `continue` في جسم حلقة صحيح إلى منفذ مخرجات غير موجود، ويشترط أن يعيد مدقق المتصفح الحالة `failed`.

</div>

The threat model now records the browser loop-output-port mismatch and the forged-receipt regression test that closes it.

<div dir="rtl" lang="ar">

يسجل نموذج التهديد الآن اختلاف التحقق السابق في منافذ مخرجات الحلقات بين المتصفح وPython، واختبار الإيصال المزور الذي يغلق هذا الخلل.

</div>

The merged-branch cleanup workflow now deletes only branches whose pull requests have actually been merged; an explicit exception that could delete a branch from an unmerged PR was removed.

<div dir="rtl" lang="ar">

أصبح Workflow تنظيف الفروع يحذف فقط الفروع المرتبطة بطلبات دمج أُغلقت بالدمج فعليًا؛ وأزيل استثناء صريح كان يمكنه حذف فرع تابع لطلب دمج لم يُدمج.

</div>

The Python validator now checks that operation and loop output types are strings before set membership, so malformed JSON-like values produce a controlled `NovaError` rather than leaking `TypeError`; regression tests cover both paths.

<div dir="rtl" lang="ar">

يفحص مدقق Python الآن أن نوع مخرج العملية أو الحلقة نص قبل اختباره داخل مجموعة الأنواع؛ لذلك تتحول القيم المشوهة إلى `NovaError` واضح بدلاً من تسريب `TypeError`. أضيفت اختبارات انحدار للمسارين.

</div>

## Numeric portability review

The v0.1 draft specifies correctly rounded scalar `f64` primitives, including square root, as a basis for cross-platform reproducibility. A focused review found a verification gap: the original tests did not independently establish bit-identical results across runtimes or architectures. That gap is now addressed for finite tested inputs by two independent oracles: an 800-digit `Decimal.sqrt` oracle over 140 curated/seeded inputs and an exact-rational oracle over 169 input pairs (41 curated, 128 seeded) covering add/sub/mul/div, all six comparisons, negation, and absolute value, with explicit signed-zero, subnormal, overflow, underflow, and zero-divisor rules. CI checks both the Python entry paths and JavaScript results (2,028 arithmetic/comparison/unary checks for the rational suite) on Ubuntu x64 and Ubuntu ARM64 per commit, and macOS ARM64 runs the same checks in a separate scheduled/manual workflow. This is finite differential evidence, not a proof over every binary64 input or every conforming platform; see [the baseline audit](docs/AUDIT-BASELINE.md#13-numeric-portability-review--square-root-evidence-gap) and the [engineering findings ledger](FINDINGS.md#independent-binary64-square-root-oracle--مرجع-مستقل-للجذر-التربيعي-binary64) for details.

<div dir="rtl" lang="ar">

**مراجعة قابلية نقل العمليات العددية**

تحدد مسودة v0.1 عمليات `f64`، ومنها الجذر التربيعي، باعتبارها عمليات مقربة بصورة صحيحة لتأسيس قابلية إعادة الإنتاج بين المنصات. كشف تدقيق مركّز فجوة تحقق: الاختبارات الأصلية لم تثبت بصورة مستقلة تطابق النتائج بتًا ببت بين بيئات التشغيل والمعماريات. عولجت هذه الفجوة الآن للمدخلات المحدودة المفحوصة عبر مرجعين مستقلين: مرجع `Decimal.sqrt` بدقة 800 رقم على 140 مدخلًا حدّيًا ومولّدًا، ومرجع كسري دقيق على 169 زوج مدخلات (41 حدّيًا و128 مولّدًا بالبذرة) يغطي الجمع والطرح والضرب والقسمة والمقارنات الست والنفي والقيمة المطلقة، بقواعد صريحة للصفر بإشارتيه والأعداد تحت العادية والتجاوز والنقص تحت حدود التمثيل والقسمة على صفر. يفحص CI مساري Python ونتائج JavaScript (2028 فحصًا حسابيًا/مقارنة/أحاديًا للمجموعة الكسرية) على Ubuntu x64 وUbuntu ARM64 لكل التزام، ويشغّل macOS ARM64 الفحوص نفسها في Workflow منفصل مجدول ويدوي. هذه أدلة تفاضلية محدودة وليست برهانًا على كل مدخل binary64 أو كل منصة متوافقة؛ راجع [تقرير التدقيق الأساسي](docs/AUDIT-BASELINE.md#13-numeric-portability-review--square-root-evidence-gap) وسجل [النتائج الهندسية](FINDINGS.md#independent-binary64-square-root-oracle--مرجع-مستقل-للجذر-التربيعي-binary64).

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

## Development suggestions

These are proposed next steps, not claims about implemented behavior:

- Keep per-commit CI independent of hosted macOS capacity. If per-commit macOS evidence is required, add a self-hosted macOS runner or a bounded automatic re-run for the separate macOS oracle workflow; otherwise treat the scheduled/manual macOS run as best-effort evidence and record its run link in `FINDINGS.md`.
- Extend the independent numerical oracle beyond the scalar primitives now covered to composite `f64[]` and Track S statistical operations (sums, means, variance, correlations, seeded permutation/bootstrap work, and p-value adjustment), using independent exact/high-precision reference computations and shared checked-in vector fixtures for Python, JavaScript, and future backends. Keep the finite-coverage boundary explicit rather than claiming universal equivalence.
- Extend the deterministic seeded mutation suites (NOVA Text parser, JSON module loader, validator, Python receipt verifier, browser verifier, and observation archive reader) whenever a new unexpected host-language exception or acceptance disagreement is found, and commit each minimized regression case; the current fixed-seed suites and prior minimized regressions are documented above.
- Generate the support matrices and feature-status manifest from tests or from one checked-in source, so documentation cannot drift behind the implementation and historical "pending CI" notes stay clearly labeled as historical.
- Expand the browser verifier to the remaining `f64[]` and statistical operations only after their exact semantics, limits, and error behavior are specified and covered by differential tests; keep unsupported operations explicit instead of approximating them.
- Extend the Dependabot action hygiene automation to other ecosystems once lockfile-aware comparisons are available. The GitHub Actions cleaner now closes superseded open PRs and deletes obsolete `dependabot/github_actions/...` branches when every bumped action version is already pinned equal or newer on the default branch; it runs weekly or manually, never on pushes or pull requests.
- Use the reproducible limits benchmark (`benchmarks/limits_bench.py`; recorded run in `benchmarks/LIMITS.md`) as a baseline for validation and execution cost: run it on more Python versions and runners, measure additional valid and hostile workloads, and use the measurements to justify limits and guide compiler work. Keep comparisons fair and state the environment; the current checked-in run is one machine and `Budget` remains a fail-closed guardrail, not a sandbox or timing guarantee.

<div dir="rtl" lang="ar">

**اقتراحات تطوير**

هذه خطوات مقترحة لاحقًا وليست ادعاءً بسلوك منفَّذ:

- أبقِ CI لكل التزام مستقلًا عن سعة مشغّلات macOS المستضافة. إذا كان دليل macOS لكل التزام مطلوبًا، فأضف مشغّل macOS خاصًا بالمستودع أو إعادة تشغيل تلقائية محدودة لـWorkflow اختبار الجذر المنفصل؛ وإلا فتعامل مع تشغيل macOS المجدول/اليدوي كدليل أفضل جهد وسجّل رابطه في `FINDINGS.md`.
- وسّع المرجع العددي المستقل بما يتجاوز العمليات الأولية المغطاة الآن ليشمل عمليات `f64[]` المركّبة وعمليات الإحصاء في المسار S (المجاميع والمتوسطات والتباين والارتباطات وأعمال التبديل/bootstrap ذات البذرة وتصحيح قيم p)، بحسابات مرجعية مستقلة دقيقة/عالية الدقة ومجموعة متجهات مشتركة محفوظة في المستودع بين Python وJavaScript وأي منفّذ مستقبلي. أبقِ حدود التغطية المحدودة صريحة بدل ادعاء التكافؤ الشامل.
- وسّع مجموعات الطفرات الحتمية ذات البذور (محلّل NOVA Text ومحمّل وحدات JSON والمدقّق ومتحقق الإيصالات في Python ومتحقق المتصفح وقارئ أرشيف الملاحظات) متى ظهر استثناء جديد غير متوقع من لغة المضيف أو اختلاف قبول، والتزم حالة انحدار مصغّرة لكل حالة؛ المجموعات الحالية والحالات المصغّرة السابقة موثقة أعلاه.
- ولّد مصفوفات الدعم وبيان حالة الميزات من الاختبارات أو من مصدر واحد مُتحقَّق منه، حتى لا تتخلف الوثائق عن التنفيذ وتبقى ملاحظات «CI معلق» التاريخية موسومة بوضوح كتاريخية.
- وسّع متحقق المتصفح إلى بقية عمليات `f64[]` والعمليات الإحصائية فقط بعد تحديد دلالتها الدقيقة وحدودها وسلوك أخطائها وتغطيتها باختبارات تفاضلية؛ وأبقِ العمليات غير المدعومة صريحة بدل تقريبها.
- وسّع أتمتة نظافة طلبات Dependabot لإجراءات GitHub Actions إلى بقية المنظومات متى توفرت مقارنات تراعي ملفات القفل. المنظّف الحالي يغلق طلبات الدمج المفتوحة المتجاوزة ويحذف فروع `dependabot/github_actions/...` القديمة عندما تكون كل إصدارات الإجراءات المرفوعة مساوية أو أقدم من تثبيت على الفرع الافتراضي؛ ويعمل أسبوعيًا أو يدويًا فقط، لا عند الدفع أو طلبات الدمج.
- استخدم قياس الحدود القابل لإعادة الإنتاج (`benchmarks/limits_bench.py`؛ التشغيل المسجل في `benchmarks/LIMITS.md`) خط أساس لكلفة التحقق والتنفيذ: شغّله على مزيد من إصدارات Python والمشغّلات، وقس أحمالًا صالحة وعدائية إضافية، واستخدم القياسات لتبرير الحدود وتوجيه عمل المترجم. أبقِ المقارنات عادلة واذكر البيئة؛ التشغيل المحفوظ الحالي على جهاز واحد و`Budget` تبقى حاجزًا فاشل الإغلاق لا صندوق رمل ولا ضمانًا زمنيًا.

</div>

## Contributing

A proposal should include the problem, exact semantics, input/output types, effects and authority requirements, failure cases, security implications, a minimal example, conformance tests, and expected performance costs. Do not describe a feature as implemented until code and tests demonstrate it.

Project policies: [release and versioning](docs/policies/release-versioning.md) ? [contribution, RFC, and evidence](docs/policies/contribution-rfc-evidence.md).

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


## Reproducible computation pilot · تجربة الحساب القابل لإعادة التحقق

The experimental CI pilot at `tools/reproducibility_experiment.py` runs 20 fixed, deterministic `i32` arithmetic/comparison cases through an independent Python oracle, the NOVA reference interpreter, and the experimental Python backend. It creates and verifies NOVA receipts, then changes each result and recomputes its public digest to test whether semantic replay still rejects the altered claim. The report records correctness counts and per-path timings.

**Scope limitation:** this is an execution/reproducibility pilot, not an AI-model benchmark. No LLM generates answers, so model accuracy, prompt sensitivity, token use, and end-to-end cost are not measured. The small operation set and CI timing do not establish general language superiority or performance. Receipts establish reproducibility under the declared implementations, not author identity or truth of a real-world claim.

<div dir="rtl" lang="ar">

## تجربة أولية للحساب القابل لإعادة التحقق

يشغّل اختبار CI التجريبي في `tools/reproducibility_experiment.py` عشرين حالة حسابية ومنطقية ثابتة وحتمية من نوع `i32` عبر مرجع مستقل مكتوب بـPython، والمفسّر المرجعي لـNOVA، ومنفّذ Python التجريبي. ينشئ إيصالات NOVA ويتحقق منها، ثم يغيّر نتيجة كل إيصال ويعيد حساب البصمة العامة لاختبار ما إذا كانت إعادة التنفيذ الدلالية سترفض الادعاء المعدّل. يسجل التقرير أعداد النتائج الصحيحة وأزمنة كل مسار.

**حدود النطاق:** هذه تجربة تنفيذ وقابلية إعادة إنتاج، وليست اختبارًا لنموذج ذكاء اصطناعي. لا يُستخدم أي نموذج لغوي لتوليد الإجابات؛ لذلك لا نقيس دقة النموذج أو حساسيته لصياغة الطلب أو استهلاك الرموز أو التكلفة الكلية. مجموعة العمليات صغيرة وقياسات CI لا تثبت تفوق NOVA كلغة عامة أو تفوقها في الأداء. تثبت الإيصالات قابلية إعادة الإنتاج وفق المنفّذات المعلنة، لا هوية المنشئ ولا صحة ادعاء عن العالم الحقيقي.

</div>


The pilot also includes a deliberate wrong-algorithm negative control: the task is to multiply 6 by 7, but the valid graph performs addition. NOVA successfully reproduces the graph's result (13), while the independent task oracle identifies that it is not the requested answer (42). This is intentional: a receipt proves what the declared graph computed, not that the graph correctly represents the user's task or that its specification is true.

<div dir="rtl" lang="ar">

تتضمن التجربة أيضًا حالة ضبط سلبية بخوارزمية خاطئة عمدًا: المطلوب ضرب 6 في 7، لكن الرسم الصحيح بنيويًا ينفّذ عملية الجمع. تنجح NOVA في إعادة إنتاج نتيجة الرسم (13)، بينما يكتشف مرجع المهمة المستقل أنها ليست الإجابة المطلوبة (42). هذا مقصود: الإيصال يثبت ما حسبه الرسم المعلن، ولا يثبت أن الرسم يمثّل طلب المستخدم بشكل صحيح أو أن مواصفاته صحيحة.

</div>


## Parallel execution / التنفيذ المتوازي

NOVA's roadmap is executed through parallel workstreams rather than a strictly serial stage queue. Research and isolated prototypes can advance together while integration remains subject to explicit semantic, conformance, security, and release gates. See the [English execution program](docs/PARALLEL-EXECUTION-PLAN.md) and [برنامج التنفيذ بالعربية](docs/PARALLEL-EXECUTION-PLAN.ar.md). Opening workstreams is not a claim that their implementation is complete.

<div dir="rtl" lang="ar">

تُنفذ خارطة NOVA عبر مسارات عمل متوازية بدل انتظار اكتمال كل مرحلة قبل بدء التالية. يمكن أن يتقدم البحث والنماذج المعزولة معًا، بينما يظل الدمج خاضعًا لبوابات الدلالات والمطابقة والأمان والإصدار. راجع [برنامج التنفيذ بالعربية](docs/PARALLEL-EXECUTION-PLAN.ar.md) و[النسخة الإنجليزية](docs/PARALLEL-EXECUTION-PLAN.md). فتح المسارات لا يعني اكتمال تنفيذها.

</div>


## Active workstream artifacts / مخرجات المسارات الجارية

- [Stage 0 inventory and audit coverage](docs/STAGE-0-CONTENT-AUDIT.md) — partial inventory and targeted review; not a completed full audit.
- [Core v1 semantic decision queue](docs/CORE-V1-DECISION-QUEUE.md) — open decisions and evidence gates; not a frozen specification.

<div dir="rtl" lang="ar">

- [جرد المرحلة 0 ونطاق التدقيق](docs/STAGE-0-CONTENT-AUDIT.md) — جرد ومراجعة مستهدفة جزئية، وليس تدقيقًا شاملًا مكتملًا.
- [قائمة القرارات الدلالية لـ Core v1](docs/CORE-V1-DECISION-QUEUE.md) — القرارات المفتوحة وبوابات الأدلة، وليست مواصفة نهائية مجمدة.

</div>


## W0/W1 artifacts / مخرجات المسارين W0 وW1

- [Stage 0 audit ledger — English](docs/STAGE-0-CONTENT-AUDIT.md) · [العربية](docs/STAGE-0-CONTENT-AUDIT.ar.md)
- [Core v1 decision queue — English](docs/CORE-V1-DECISION-QUEUE.md) · [العربية](docs/CORE-V1-DECISION-QUEUE.ar.md)

<div dir="rtl" lang="ar">

بدأ تنفيذ مخرجات المسارين W0 وW1: سجل جرد وتدقيق المرحلة 0، وقائمة قرارات Core v1 المفتوحة، ولكل منهما نسخة عربية وإنجليزية. هذه مخرجات جزئية قيد المراجعة وليست إعلانًا عن اكتمال المرحلة 0 أو تجميد Core v1.

</div>


## W2–W4 research briefs / موجزات البحث للمسارات W2–W4

- [English research briefs](docs/PARALLEL-RESEARCH-W2-W4.md) · [الموجزات بالعربية](docs/PARALLEL-RESEARCH-W2-W4.ar.md)

<div dir="rtl" lang="ar">

أُضيفت موجزات بحث موثقة للغة وواجهات التأليف، وتكافؤ المترجمات والمنفّذات، وبيئة التشغيل والذاكرة والأمان. هذه أعمال بحث وتصميم وليست ادعاءً بتنفيذ ميزات جديدة.

</div>


Arabic companion links / روابط النسخ العربية:
- [تدقيق المرحلة 0](docs/STAGE-0-CONTENT-AUDIT.ar.md)
- [قرارات Core v1](docs/CORE-V1-DECISION-QUEUE.ar.md)
- [موجزات البحث W2–W4](docs/PARALLEL-RESEARCH-W2-W4.ar.md)


## W5–W7 research briefs / موجزات البحث للمسارات W5–W7

- [English](docs/PARALLEL-RESEARCH-W5-W7.md) · [العربية](docs/PARALLEL-RESEARCH-W5-W7.ar.md)

<div dir="rtl" lang="ar">

تغطي الموجزات المكتبة القياسية والحزم وواجهات الربط، وأدوات التطوير وSDK، ومصدر البيانات وقابلية التكرار والإثبات. وهي توثق الفجوات والاختبارات المطلوبة ولا تدعي وجود هذه البنى مكتملة.

</div>


## W8–W10 research briefs / موجزات البحث للمسارات W8–W10

- [English](docs/PARALLEL-RESEARCH-W8-W10.md) · [العربية](docs/PARALLEL-RESEARCH-W8-W10.ar.md)

<div dir="rtl" lang="ar">

تغطي هذه الموجزات بروتوكول الوكلاء، ونماذج التطبيقات والعتاد، والحوكمة والتوافق. وهي تحدد العقود والبوابات المطلوبة ولا تدعي اكتمال تنفيذها.

</div>


## Stage 0 test coverage map / خريطة تغطية اختبارات المرحلة 0

- [Source-to-test inventory — English](docs/STAGE-0-TEST-COVERAGE-MAP.md) · [العربية](docs/STAGE-0-TEST-COVERAGE-MAP.ar.md)
- [Operation registry to reviewed tests — English](docs/OPERATION-REGISTRY-TEST-TRACE.md) · [العربية](docs/OPERATION-REGISTRY-TEST-TRACE.ar.md)

<div dir="rtl" lang="ar">

أُضيفت خريطة تربط مناطق المصدر بمجموعات الاختبار، وتتبع لعائلات العمليات المسجلة إلى أجسام الاختبارات. كما أُضيفت اختبارات رسم مباشرة لمجموعات i32 والمنطق وi64 وعمليات f64 وSpearman وBootstrap في منفّذي Python المرجعي والمترجم. نجحت مصفوفة CI على Python 3.10 و3.12 و3.13 (469 اختبارًا لكل إصدار)، مع مطابقة 129/129 للمفسّر و129/129 لمنفّذ Python، و93/129 لـWASM مع تخطي 36 عملية غير مدعومة وصفر إخفاقات. نجحت كذلك مراجعة الأمن والجودة ومراجع f64 على x64 وARM64. تظل الخريطة وثيقة أدلة جزئية وليست نسبة تغطية أو إعلانًا عن اكتمال المرحلة 0.

</div>


## Resource-budget and effect-failure follow-up / متابعة ميزانية الموارد وفشل الآثار

The interpreter's work estimate now charges both samples for `core.stats.permutation_test.mean_diff` and `core.stats.bootstrap_ci.mean_diff`. These operations process the pooled or independently resampled contents of both arrays; charging only the first sample undercounted work whenever the second sample was non-empty. Regression tests use unequal sample lengths and check the exact `max_work` boundary in `tests/test_budget.py`. This changes only budget enforcement for unequal-size samples, not statistical results.

Trace handler failure behavior is also tested across the reference interpreter and compiled Python backend: a host-handler exception aborts execution and propagates to the caller, but host effects completed before that exception are not rolled back. This is an external side-effect boundary, not a transaction.

<div dir="rtl" lang="ar">

أصبحت ميزانية العمل في المفسّر تحتسب حجم العينتين معًا في العمليتين `core.stats.permutation_test.mean_diff` و`core.stats.bootstrap_ci.mean_diff`. فهاتان العمليتان تعالجان محتوى العينتين المدمج أو تعيدان سحب كل عينة على حدة؛ وكان احتساب حجم العينة الأولى فقط يقلل تقدير العمل عندما تختلف الأحجام. تتحقق اختبارات الانحدار في `tests/test_budget.py` من أحجام غير متساوية ومن الحد الدقيق لـ`max_work`. يؤثر هذا التغيير فقط في فرض الميزانية للعينات غير المتساوية، ولا يغير النتائج الإحصائية.

كما أصبحت دلالات فشل متعامل trace مختبرة في المفسّر المرجعي ومنفّذ Python المترجم: يؤدي استثناء المتعامل المضيف إلى إيقاف التنفيذ وانتقال الاستثناء إلى المستدعي، لكن الآثار الخارجية التي اكتملت قبل الاستثناء لا يتم التراجع عنها. هذه حدود آثار خارجية وليست معاملة ذرية.

</div>


## Nested execution budget accounting / محاسبة ميزانية التنفيذ المتداخل

The interpreter now shares the run's `max_steps` and `max_work` counters across recursively executed conditional regions and loop-body graphs. Previously, a selected nested region received a fresh local counter, so its nodes were not included in the caller's total. Conditional regions may nest up to 16 levels, and loop bodies may contain conditional regions, so this could under-enforce caller-supplied budgets. The recursive calls now use one run-scoped step/work counter while retaining the existing per-iteration cell-budget behavior.

Regression tests cover both a nested conditional graph (7 executed nodes) and a conditional region inside a loop body (19 executed nodes), checking that one unit below the exact boundary fails and the exact boundary succeeds. This changes budget enforcement only; control-flow results are unchanged.

<div dir="rtl" lang="ar">

أصبح المفسّر يشارك عدّادي `max_steps` و`max_work` على مستوى التشغيل الواحد بين المناطق الشرطية المنفذة تكراريًا ورسوم أجسام الحلقات. سابقًا، كانت المنطقة المتداخلة المختارة تحصل على عدّاد محلي جديد، فلا تدخل عقدها في مجموع المستدعي. ويسمح تصميم المناطق الشرطية بالتداخل حتى 16 مستوى، كما يمكن أن يحتوي جسم الحلقة على منطقة شرطية؛ لذلك كان من الممكن عدم فرض الميزانية المطلوبة بالكامل. تستخدم الاستدعاءات المتداخلة الآن عدّاد خطوات وعمل مشتركًا للتشغيل، مع الحفاظ على سلوك ميزانية الخلايا لكل تكرار.

تغطي اختبارات الانحدار رسمًا شرطيًا متداخلًا (7 عقد منفذة) ومنطقة شرطية داخل جسم حلقة (19 عقدة منفذة)، وتتحقق من رفض وحدة واحدة أقل من الحد الدقيق وقبول الحد نفسه. يؤثر هذا التغيير في فرض الميزانية فقط، ولا يغير نتائج التحكم في التدفق.

</div>


## Strict receipt envelope validation / التحقق الصارم من غلاف الإيصال

Python and browser receipt verification now enforce the declared JSON shape before replay: `graph` must be a resolved non-empty graph-name string; `module`, `inputs`, and `result` must be JSON objects; V0.2 `contracts` must be an object; and `digests` must contain exactly the version-specific required keys. This closes cases where JSON text was accepted in place of the embedded module, an array of input pairs was silently coerced into a mapping, a null graph selected the default graph, or unknown digest fields were ignored. The browser's raw JSON reader also rejects duplicate object keys at any nesting depth, matching the Python CLI's `object_pairs_hook` behavior. Valid receipts produced by `make_receipt` are unchanged.

Regression tests cover both receipt versions in Python and the browser verifier, and reseal altered fields where relevant, so rejection is based on schema rather than stale digest detection. A cross-runtime agreement test requires both verifiers to reject the same malformed shapes. Receipts remain unsigned reproducibility evidence, not proof of authorship or truth.

<div dir="rtl" lang="ar">

أصبح متحققا Python والمتصفح يفرضان شكل JSON المعلن قبل إعادة التنفيذ: يجب أن يكون `graph` نصًا غير فارغ يحدد اسم الرسم، وأن تكون `module` و`inputs` و`result` كائنات JSON، وأن تكون `contracts` في V0.2 كائنًا، وأن يحتوي `digests` على المفاتيح المطلوبة لهذا الإصدار دون زيادة أو نقص. يغلق هذا حالات قبول نص JSON بدل كائن الوحدة، أو تحويل قائمة أزواج المدخلات ضمنيًا إلى قاموس، أو استخدام `null` لاختيار الرسم الافتراضي، أو تجاهل مفاتيح بصمات غير معروفة. ويرفض قارئ JSON في المتصفح كذلك مفاتيح الكائنات المكررة على أي مستوى من التداخل، بما يطابق سلوك Python CLI. لا تتغير الإيصالات الصحيحة التي ينتجها `make_receipt`.

تغطي اختبارات الانحدار الإصدارين في Python ومتحقق المتصفح، وتعيد حساب البصمات عند تعديل الحقول ذات الصلة، لكي يكون الرفض بسبب مخالفة المخطط لا بسبب بصمة قديمة فقط. ويشترط اختبار الاتفاق بين البيئتين رفض المتحققين للأشكال المشوهة نفسها. تظل الإيصالات دليلًا غير موقّع على قابلية إعادة الإنتاج، وليست إثباتًا لهوية المنشئ أو لصحة الادعاء.

</div>



### Effect-free receipt replay and safe CLI inputs

PR #685 gives each receipt and each verifier backend a fresh inert capability state, and routes effectful operations through deterministic in-memory replay substitutes. The receipt CLI now opens only regular non-symlink files with no-follow flags, and signed wrappers reject unknown/missing fields before canonicalization. Exact-head CI is pending. External effects are not performed during receipt generation or replay; the receipt records that deterministic in-memory stubs stand in for them, and does not claim to prove external outcomes.

## Prototype-safe browser receipt outputs / حماية مفاتيح مخرجات الإيصال في المتصفح

The browser verifier now stores dynamically named graph outputs and contract verdicts in null-prototype objects. This preserves legal NOVA identifiers such as `__proto__` as ordinary own data keys instead of invoking JavaScript's inherited prototype setter. Regression tests cover both a V0.1 output named `__proto__` and a V0.2 `ensure` node with that identifier, including forged receipts whose digests are recomputed.

<div dir="rtl" lang="ar">

أصبح متحقق المتصفح يخزن مخرجات الرسوم وأحكام العقود ذات الأسماء الديناميكية في كائنات بلا prototype. يحافظ هذا على معرّفات NOVA القانونية مثل `__proto__` كمفاتيح بيانات عادية مملوكة للكائن، بدل استدعاء setter الموروث الخاص بـprototype في JavaScript. تغطي اختبارات الانحدار مخرج V0.1 باسم `__proto__` وعقدة `ensure` في V0.2 بهذا المعرّف، بما في ذلك إيصالات مزورة أُعيد حساب بصماتها.

</div>

## Aggregate module node limit in browser receipts / حد إجمالي لعقد الوحدة في إيصالات المتصفح

The browser verifier now enforces the same default aggregate node ceiling as the Python validator: at most 250,000 nodes across the whole module, in addition to the existing 100,000-node per-graph ceiling and 64-graph limit. Previously, the browser checked only each graph separately, so a module containing many individually valid large graphs could pass browser validation even though Python rejected the aggregate count. A regression receipt uses three graphs below the per-graph ceiling but above the module-wide total and must be rejected before replay.

<div dir="rtl" lang="ar">

أصبح متحقق المتصفح يفرض الحد الافتراضي الإجمالي نفسه الذي يفرضه مدقق Python: بحد أقصى 250,000 عقدة في الوحدة كلها، بالإضافة إلى حد 100,000 عقدة لكل رسم وحد 64 رسمًا. سابقًا، كان المتصفح يفحص كل رسم منفردًا فقط؛ لذلك كان يمكن لوحدة تحتوي على عدة رسوم كبيرة، كل منها ضمن الحد، أن تجتاز تحقق المتصفح رغم رفض Python للمجموع الكلي. يستخدم اختبار الانحدار إيصالًا بثلاثة رسوم كل منها دون الحد الفردي لكن مجموعها يتجاوزه، ويشترط رفضه قبل إعادة التنفيذ.

</div>

## Unicode identifier length parity / توحيد حساب طول المعرّفات Unicode

The browser verifier now measures graph-name and node-id limits in Unicode code points, matching Python's string length semantics. It previously used JavaScript String.length, which counts UTF-16 code units; a 129-character supplementary-plane identifier therefore appeared as 258 units and was rejected by the browser even though Python accepted it under the 256-character limit. Regression tests cover both graph names and node IDs containing 129 supplementary-plane characters.

<div dir="rtl" lang="ar">

أصبح متحقق المتصفح يقيس حد طول اسم الرسم ومعرّف العقدة بنقاط Unicode، بما يطابق طريقة Python في حساب طول النص. كان يستخدم سابقًا String.length في JavaScript، وهي تحسب وحدات UTF‑16؛ لذلك كان معرّف من 129 محرفًا خارج BMP يظهر بطول 258 وحدة ويرفضه المتصفح رغم قبول Python له ضمن حد 256 محرفًا. تغطي اختبارات الانحدار أسماء الرسوم ومعرّفات العقد التي تحتوي على 129 محرفًا خارج BMP.

</div>

## Experiment and Finding schema validator / مدقق مخطط التجربة والنتيجة

`src/nova/experiment.py` adds strict JSON schemas and a fail-closed validator for preregistered `nova.experiment/0.1` documents and `nova.finding/0.1` findings, exposed through `python -m nova.experiment` and the `nova-experiment` command. An experiment records a non-empty hypothesis and explicit null model, preregistered alpha/test/permutation count/seed, hashed data references, and a declared comparison family with Bonferroni or Benjamini-Hochberg correction. A finding must bind the exact canonical experiment digest, cover exactly the declared comparisons, include `testCount`, and report corrected p-values that match the declared correction. A `supported` finding requires a corrected p-value at or below the preregistered alpha; a `refuted` finding must not contain one; a non-`unreviewed` finding requires its experiment for validation. Changed experiments create a new document with an optional `supersedes` link and mandatory non-empty reason. This is a validator for data interchange, not an experiment engine or proof of scientific truth. Archive-backed Finding replay is provided separately by `src/nova/archive.py` (`finding_to_archive` and `replay_archive_finding`): it re-executes the bound receipts and requires the recomputed Finding to match the archived Finding exactly. Each comparison must be bound to its own statistical result producer; the same producer cannot be counted twice through aliased output names. Replay establishes reproducibility under the recorded executors, not truth, preregistration timing, source authenticity, or authorship.

```text
python -m nova.experiment experiment.json
python -m nova.experiment finding.json --experiment experiment.json
```

<div dir="rtl" lang="ar">

يضيف `src/nova/experiment.py` مخططات JSON صارمة ومدققًا يرفض الفشل المغلق لمستندات `nova.experiment/0.1` المسجلة مسبقًا ونتائج `nova.finding/0.1`، ويتاح عبر `python -m nova.experiment` وأمر `nova-experiment`. تسجل التجربة فرضية غير فارغة ونموذجًا صفريًا صريحًا، ومستوى الدلالة والاختبار وعدد التبديلات والبذرة المسجلة مسبقًا، ومراجع بيانات مبصومة، وعائلة مقارنات معلنة مع تصحيح Bonferroni أو Benjamini-Hochberg. يجب أن ترتبط النتيجة ببصمة التجربة القانونية الدقيقة، وأن تغطي المقارنات المعلنة بالضبط، وأن تتضمن `testCount`، وأن تقدم قيم p مصححة تطابق التصحيح المعلن. تتطلب النتيجة `supported` قيمة p مصححة عند مستوى alpha المسجل أو أقل؛ ويجب ألا تحتوي النتيجة `refuted` على ذلك؛ وتتطلب أي نتيجة ليست `unreviewed` مستند التجربة للتحقق. إنشاء تجربة معدلة يستلزم مستندًا جديدًا مع رابط `supersedes` اختياري وسبب غير فارغ إلزامي. هذا مدقق لتبادل البيانات، وليس محرك تجارب أو إثباتًا للحقيقة العلمية. وتوفر `src/nova/archive.py` إعادة تشغيل النتائج المؤرشفة (`finding_to_archive` و`replay_archive_finding`) بصورة منفصلة: تعيد تنفيذ الإيصالات المرتبطة وتشترط تطابق النتيجة المعاد حسابها مع النتيجة المؤرشفة تمامًا. يجب ربط كل مقارنة بمنتِج إحصائي مستقل؛ ولا يجوز احتساب المنتِج نفسه مرتين حتى عند استخدام أسماء مخرجات مستعارة. تثبت إعادة التشغيل قابلية التكرار وفق المنفذات المسجلة، لا صحة الفرضية أو سبق التسجيل المسبق لرؤية البيانات أو أصالة المصدر أو هوية المؤلف.

</div>


## Local orchestration helper

The deterministic local task-registry helper is documented in [docs/orchestration/README.md](docs/orchestration/README.md). It reports task status, selects dependency-ready work, and validates registry structure and declared path ownership. It does not spawn agents, access networks, or prove that a task is complete; statuses require repository evidence.

<div dir="rtl" lang="ar">

## أداة تنسيق العمل المحلية

توثّق [docs/orchestration/README.md](docs/orchestration/README.md) أداة محلية حتمية لقراءة سجل المهام وعرض حالتها واختيار المهام الجاهزة بعد استيفاء الاعتماديات والتحقق من بنية السجل وتعارض مسارات الملكية. لا تشغّل وكلاء ولا تتصل بالشبكة ولا تثبت اكتمال أي مهمة؛ يجب أن تستند الحالات إلى أدلة فعلية من المستودع.

</div>


## S2-5 partial: two-proportion power and MDE

The Python interpreter, compiled Python backend, and browser verifier provide `core.stats.power.two_proportion` and `core.stats.mde.two_proportion`. They simulate equal-sized independent Bernoulli groups and evaluate each simulated 2×2 table with the two-sided probability-ordering Fisher exact test. SplitMix64 and a 53-bit Bernoulli threshold make the simulation reproducible; the browser verifier reproduces the same stream and compares exact rational Fisher p-values against the exact binary64 alpha. MDE searches for a positive increase over the baseline using a fixed-seed 24-step bisection. Both operations enforce simulation/work limits; browser replay reports work above a 5,000,000-unit replay cap as `unsupported`. The returned power is a Monte Carlo rejection fraction, not a confidence interval or a guarantee; see [docs/statistical-power-contract.md](docs/statistical-power-contract.md). WASM support is not implemented.

<div dir="rtl" lang="ar">

## تنفيذ جزئي لـS2-5: قدرة اختبار نسبتين والحد الأدنى للأثر

يوفر المفسّر وواجهة Python المترجمة ومتحقق المتصفح العمليتين `core.stats.power.two_proportion` و`core.stats.mde.two_proportion`. تحاكي هذه المنفذات مجموعتين مستقلتين متساويتين في الحجم من نتائج برنولي، وتقيّم كل جدول 2×2 باختبار Fisher الدقيق ثنائي الطرف وفق ترتيب الاحتمالات. يضمن SplitMix64 وعتبة برنولي ذات 53 بت قابلية إعادة التجربة بالبذرة نفسها؛ ويعيد متحقق المتصفح التدفق نفسه ويقارن قيم p الكسرية الدقيقة لاختبار Fisher مع alpha الثنائية الدقيقة. يبحث MDE عن أصغر زيادة موجبة فوق نسبة الأساس باستخدام بحث ثنائي حتمي من 24 خطوة وبأرقام عشوائية مشتركة. توجد حدود صريحة للمحاكاة والعمل؛ ويرفض المتصفح العمل الذي يتجاوز سقف إعادة التشغيل البالغ 5,000,000 وحدة بوصفه `unsupported`. القدرة المعادة نسبة رفض تجريبية وليست مجال ثقة أو ضمانًا لنتيجة دراسة مستقبلية. راجع [docs/statistical-power-contract.md](docs/statistical-power-contract.md). دعم WASM غير منفذ.

- 2026-12-30: S1-4 WASM host-memory preflight and transpose integration (implemented and CI-verified, partial): `src/nova/wasm_memory.py` adds explicit little-endian finite f64[] packing/unpacking, exact integer-to-binary64 bounds, 8-byte aligned wasm32 pointer/length validation with a reserved null guard, overflow and actual-memory checks, and deterministic non-overlapping buffer planning capped at 64 MiB and 1,024 buffers. Direct span/plan construction is validated. `tests/test_wasm_memory.py` covers signed zero/subnormals, invalid values, span bounds, overlap, fan-out and budget exhaustion. Integrated into `src/nova/wasm.py` and the Node runner for one bounded row-major `f64[]` input → `core.f64m.transpose` → `f64[]` output. Exact-head PR #480 head `9e8116f1d8a7886715e5c79b15b6417e6b6b8a61` passed all required tests on Python 3.10/3.12/3.13 and both f64 oracle architectures (Actions run `52775715773`); read-only security audit `52775716492` passed. PR #480 merged as `403c3317010638f1c2850f054de3d7494fa06517`. S1-4 remains partial: `core.f64m.matmul` and broader array graphs remain unsupported and fail closed. · تم دمج نقل المصفوفات المحدود لـWASM بعد نجاح CI على إصدارات Python الثلاثة وفحص الأمان؛ تظل S1-4 جزئية لأن ضرب المصفوفات ومسارات المصفوفات العامة لم تُنفذ.
</div>


## U1-1 canonical serialization / IDs / graph validation / version compatibility spec

`docs/design/canonical-serialization.md` records the current verifiable contract for canonical JSON/digest serialization, identifier and reference rules, closed-schema source-map handling (source maps are non-semantic and currently rejected as unknown `nova.graph/0.1` fields), graph validation, and version compatibility for `nova.graph/0.1` and receipt formats. The pinned behavior is covered by `tests/test_canonical_serialization.py`. This is a Stage 1 specification/contract record, not a frozen Core v1 guarantee or a proof of implementation completeness.

<div dir="rtl" lang="ar">

## U1-1: عقد التسلسل المعياري والمعرّفات والتحقق من الرسم والتوافق بين الإصدارات

يسجل الملف `docs/design/canonical-serialization.md` العقد القابل للتحقق حاليًا بشأن تسلسل JSON وبصماته المعيارية، وقواعد المعرّفات والمراجع، والتعامل مع حقول خرائط المصدر وفق مخطط مغلق (خرائط المصدر غير دلالية، وتُرفض حاليًا باعتبارها حقولًا غير معروفة في `nova.graph/0.1`)؛ كما يوثق التحقق من الرسم والتوافق بين إصدارات `nova.graph/0.1` وصيغ الإيصالات. وتثبت الاختبارات `tests/test_canonical_serialization.py` السلوك المحدد. هذا سجل مواصفة وعقد ضمن المرحلة الأولى، وليس ضمانًا نهائيًا مجمدًا لـCore v1 ولا برهانًا على اكتمال التنفيذ.

</div>


## U10-1 graphics abstraction and rendering backend

src/nova/graphics.py provides a small deterministic graphics abstraction (library layer, not Core graph ops): a 
ova.graphics.scene/0.1 scene model (Canvas, Color, Rect, Circle, Line) plus swappable rendering backends. Built-in backends: svg (deterministic SVG markup), ppm (deterministic software-rasterized ASCII PPM/P3 with alpha compositing), and 
ull (debug command listing). The same validated scene renders through any backend via 
ender(scene, backend=...). No device, window, or GPU dependency; unsupported/invalid inputs fail closed with NovaError.

<div dir=" rtl\ lang=\ar\>

## U10-1: طبقة تجريد الرسوميات وخلفية العرض

توفر src/nova/graphics.py طبقة مكتبة حتمية صغيرة (ليست عمليات Core graph): نموذج مشهد 
ova.graphics.scene/0.1 (Canvas, Color, Rect, Circle, Line) مع خلفيات عرض قابلة للتبديل. الخلفيات المضمنة: svg (مخرجات SVG حتمية)، وppm (تصيير برمجي نقطي حتمي بصيغة PPM/P3 مع دمج alpha)، و
ull (قائمة أوامر للتشخيص). يمكن عرض المشهد نفسه عبر أي خلفية بـ 
ender(scene, backend=...). لا اعتماد على جهاز/نافذة/GPU؛ والمدخلات غير المدعومة/غير الصالحة تفشل بشكل مغلق عبر NovaError.

</div>


The experimental NOVA Text LSP rejects malformed JSON-RPC request identifiers (null, booleans, fractional numbers, arrays, and objects) before dispatch; valid string and integer identifiers remain supported. This is protocol hardening, not full LSP conformance.

The experimental native AOT backend validates its compiler timeout as a positive integer before graph compilation or launching a host compiler; invalid values fail with a structured `NovaError`.

- 2026-12-30: U3-7 service providers (partial): the Python provider API supports graph-declared `Trace.Write`, `File.Read`, `Clock.Read`, and `Random.Read` with deterministic `RecordingTrace`, `FixtureFiles`, `FixedClock`, and `SeededRandom` providers. `nova.provided-receipt/0.1` records provider identities/configuration digests and replays using the same providers; it is unsigned and separate from `nova.receipt/0.1–0.3`. Fixture paths are canonicalized and alias/file-parent collisions are rejected (PR #452); clock/random providers and provider receipts were added in PR #467. The current U3-7 hardening now validates and snapshots provider metadata before opening grants, validates every returned `Capability` authority before graph execution, and attempts all grant/provider cleanup even when one close fails. Regression coverage is in `tests/test_service_effects.py`. The preceding code head passed full-main CI [52785816467](https://github.com/md1god/NOVA/actions/runs/52785816467); the new preflight/lifecycle changes require exact-head CI before being called verified. Remaining: no NOVA Text `needs/provide` syntax, no signed/standard-receipt integration, and clock/random operations remain unsupported outside interpreter and compiled Python. This is not a sandbox or a completed service/effect system; see [U3-7 design](docs/design/service-effects.md).

- 2026-12-30: Repository branch cleanup now prunes merged PR heads and stale task branches only when their tree equals `main` or their tip is fully contained in `main`, with open-PR/ref/protection rechecks. It preserves branches containing unique changes and explicitly excludes `feat/nova-orchestrator-2026-12-25`. · تنظيف فروع المستودع يحذف فروع PR المدموجة والفروع القديمة فقط عندما يطابق محتواها `main` أو يكون رأسها سلفًا له، مع إعادة فحص PR المفتوح والرأس والحماية؛ ويحافظ على الفروع ذات التغييرات الفريدة ويستثني الفرع المحمي صراحةً.

**U12-1 proof artifacts (partial).** Execution receipts remain replayable records in `nova.receipt/0.1–0.3`. A separate `nova.proof-artifact/0.1` validator checks closed envelope fields, base64 payload digests, assumptions and resource limits. Its report always says `formal_status: incomplete`; no proof checker or formal theorem acceptance is implemented.

- **U12-1 artifacts (جزئي):** تبقى إيصالات التنفيذ ضمن `nova.receipt/0.1–0.3` لإعادة تشغيل النتيجة. أضيف مدقق منفصل لغلاف `nova.proof-artifact/0.1` يتحقق من الحقول وحمولات base64 والـdigests والافتراضات وحدود الموارد. يظل التقرير دائماً `formal_status: incomplete`؛ لا يوجد مدقق براهين أو قبول مبرهنة رسمية بعد.

**U11-1 scientific numerics (partial).** NOVA has library-layer SI dimensions, unit conversion, quantities and first-order uncertainty propagation, plus finite f64/matrix/statistics operations and bounded tensor/stream descriptors. The FIR helper adds deterministic bounded convolution with explicit full/same/valid boundaries and exact binary-rational accumulation rounded once per output. FFT/IFFT, IIR, complex spectra, audio decoding, GPU kernels and Core dispatch remain unimplemented.

**S3-1 text frequency (partial).** The Core registry adds bounded `core.text.token.frequency` and `core.text.ngram.frequency` for the validator, reference interpreter and compiled-Python backend. They use pinned `whitespace_1` tokenization, explicit `none`/`arabic_1` normalization and canonical `nova.text-frequency/0.1` JSON-string output. Browser, WASM and Native C11 remain unsupported; FFT/IFFT, filters and audio decoding are not implemented.

## Bounded propositional proof checking (partial)

NOVA now has a small independent kernel for a restricted intuitionistic propositional logic. It checks explicit proof terms for implication, conjunction, disjunction and falsity against declared assumptions, with strict JSON/version/digest checks and hard limits on payloads, nodes and depth. Proof reports can say that a derivation was checked, rejected or unsupported. They deliberately retain `formal_status: incomplete`: the checker does not prove that a NOVA graph or compiler implements the proposition, and it does not validate external assumptions.

### فحص البراهين القضاياوية (جزئي)

تضم NOVA نواة صغيرة مستقلة لفحص استدلالات منطق القضايا المحدود، مع فروض معلنة وقواعد مغلقة وحدود صارمة للبيانات والعقد والعمق. قد يقرر التقرير أن الاشتقاق فُحص أو رُفض أو غير مدعوم، لكنه يبقي `formal_status: incomplete`: لا يثبت أن رسم NOVA أو مترجمها يحقق القضية، ولا يتحقق من صحة الفروض الخارجية.

- 2026-12-30: S1-4 CI follow-up: corrected the WASM postcondition error classification/message, repaired the binary-header regression assertion, and reconciled the matrix-contract support wording. All fixes are included in merged PR #480 and passed the exact-head CI matrix and read-only security audit.

- 2026-12-30: S1-4 boundary parity follow-up: WASM `f64[]` outputs are now returned as lists, matching the reference interpreter's public result shape while preserving validated binary64 values. The tuple-vs-list regression was corrected and passed the exact-head Python 3.10/3.12/3.13 matrix in merged PR #480.

- 2026-12-30: merged-PR branch cleanup is idempotent under concurrent prune/delete workflows. The workflow delegates deletion to `tools/delete_merged_pr_branch.sh`; it treats only GitHub's explicit `Reference does not exist` response as success (the prune job may have already removed the ref), while authentication/permission/other API failures remain failures. `tests/test_delete_merged_branch_workflow.py` exercises success, already-absent refs, unrelated API failures, and protecting `main`.

- 2026-12-30: PR #481 CI found a test-fixture lifetime issue: the fake GitHub argument log was read after its temporary directory had been removed. The test now captures the log before cleanup; corrected PR #481 head `5d01023b03dc62395dc2f21d6abc863eee0d83e7` passed Python 3.10/3.12/3.13 and both f64 oracle jobs (run `52780713036`), and read-only security audit `52780713680` passed. PR #481 merged as `95c270cfebf8ccdac53ccf18d59e51940d7df991`.

- 2026-12-30: The NOVA autopilot now bounds provider readiness checks to two rounds with a 120-second timeout per model. Permanent model errors are dropped immediately; transient failures receive one retry, then the run exits with a clear shortage so the hourly schedule can retry instead of idling through the full five-hour task budget.

- 2026-12-31: U0-5 feature-status manifest generation: `tools/nova_feature_manifest.py` now regenerates `docs/FEATURE-STATUS.json` from the live operation passports and the recorded v0.1 conformance baseline, validates their consistency, and supports `--check` drift detection. The declarative feature descriptions remain reviewed data in `src/nova/catalog.py`; evidence counts are recorded in the manifest's `evidence` section. · توليد ملف حالة الميزات: يعيد `tools/nova_feature_manifest.py` توليد `docs/FEATURE-STATUS.json` من جوازات العمليات الحية وأساس التوافق v0.1 المسجل، ويتحقق من اتساقها ويدعم `--check` لكشف الانحراف. تبقى أوصاف الميزات بيانات مراجعة في `src/nova/catalog.py`، وتسجل أعداد الأدلة في قسم `evidence`.

- 2026-12-31: U13-1 structured concurrency foundation: `src/nova/concurrency.py` adds owned `Scope` task groups with sibling cancellation and join guarantees, cooperative `CancellationToken`s, bounded FIFO `Channel`s, owner-checked `Mutex`, bounded `Semaphore`, 64-bit `AtomicInt` ordering/bounds checks, and async `gather_ordered`/`run_async` helpers (28 tests in `tests/test_concurrency.py`; design in `docs/design/structured-concurrency.md`). This is a host library layer, not Core syntax or a WASM feature. · أساس التزامن المنظم: يضيف `src/nova/concurrency.py` نطاقات مهام مملوكة مع إلغاء الأشقاء وانتظارهم، ورموز إلغاء تعاونية، وقنوات FIFO محدودة، و`Mutex` متتبعًا للمالك، و`Semaphore` محدودًا، و`AtomicInt` 64-بت بفحوص ترتيب وحدود، ومساعدات غير متزامنة. طبقة مكتبة مضيفة وليست صيغة Core أو ميزة WASM.

- 2026-12-31: U18-1 public specifications published: `docs/standards/specifications.md` lists versioned formats, maturity levels, versioning/compatibility rules, receipt/proof evidence separation, the package manifest/lockfile contract, and known gaps. `docs/standards/abi.md` summarizes the C ABI 0.1 scalar slice, `nova.graph/0.1`, and portable JSON envelopes (tests: `tests/test_public_spec_coverage.py`). · نُشرت المواصفات العامة: يفهرس `docs/standards/specifications.md` الصيغ المؤرخة ومستويات النضج وقواعد التوافق وفصل الإيصالات عن أدلة البرهان وعقد الحزم والثغرات المعروفة، ويلخص `docs/standards/abi.md` واجهة C ABI 0.1 وتنسيق `nova.graph/0.1` والأغلفة المحمولة.

- 2026-12-31: U14-2 agent artifacts: `src/nova/agent_artifacts.py` defines the closed `nova.agent-artifact/0.1` envelope and validated payloads for tasks, source, Core modules, plans, patches, diagnostics, tests, receipts, and proof references, with canonical SHA-256 digests, duplicate-key/non-finite-safe JSON decoding, integrity reports, and nine generated JSON Schemas under `schemas/agent/` (14 tests in `tests/test_agent_artifacts.py`; design in `docs/design/agent-artifacts.md`). Digests are integrity, not authentication; proof artifacts are references only. · عناصر عمل الوكلاء: يعرّف `src/nova/agent_artifacts.py` غلاف `nova.agent-artifact/0.1` المغلق وحمولات متحقق منها للمهام والمصدر ووحدات Core والخطط والرقاع والتشخيصات والاختبارات والإيصالات ومراجع البرهان، مع بصمات SHA-256 وقارئ JSON يرفض المفاتيح المكررة والقيم غير المنتهية وتقارير سلامة وتسعة مخططات JSON مولدة. البصمة سلامة لا مصادقة، ومراجع البرهان لا تثبت البرهان.

- 2026-12-31: U14-3 agent provider adapters: `src/nova/agents/providers.py` translates validated `nova.agent-envelope/0.1` messages into request shapes for Claude Code (CLI), Gemini, OpenAI/Codex, and local OpenAI-compatible endpoints, normalizes responses into `nova.provider-response/0.1`, rejects secret-like config keys, validates endpoints, supports custom adapter registration, and performs no network or subprocess I/O (16 tests in `tests/test_agent_providers.py`; design in `docs/design/agent-providers.md`). · محولات مزودي الوكلاء: يترجم `src/nova/agents/providers.py` رسائل `nova.agent-envelope/0.1` إلى أشكال طلبات Claude Code وGemini وOpenAI/Codex والخوادم المحلية المتوافقة مع OpenAI، ويوحّد الردود في `nova.provider-response/0.1`، ويرفض مفاتيح الإعداد الشبيهة بالأسرار، ويتحقق من الروابط، ويدعم تسجيل محولات مخصصة، دون أي اتصال شبكي أو تشغيل عمليات.

- 2026-12-31: U14-4 agent governance: `src/nova/agents/governance.py` defines closed agent roles and action sets, scoped grants bound to one agent/task/isolated branch, fail-closed authorization (including protected `spec/`, `docs/spec/`, `.github/` write denial and `main` branch rejection), versioned `nova.agent-handoff/0.1` records with canonical SHA-256 digests, and a hash-chained `HandoffLog` + verifier (20 tests in `tests/test_agent_governance.py`; design in `docs/design/agent-governance.md`). This is coordination metadata, not authentication or git enforcement. · حكام الوكلاء: يعرّف `src/nova/agents/governance.py` الأدوار والأفعال المسموحة ومنح الصلاحيات المقيدة بوكلاء ومهام وفروع معزولة، وتفويضاً يرفض افتراضياً المسارات المحمية وفروع main، وسجلات تسليم `nova.agent-handoff/0.1` ببصمات SHA-256 وسلسلة تحقق. هذه بيانات تنسيق لا مصادقة ولا فرضاً على git.

- 2026-12-31: U14-5 adversarial review and multi-model disagreement: `src/nova/agent_review.py` defines `nova.agent-review/0.1` records with enforced author/reviewer agent-and-model independence, verdict/finding consistency rules, canonical SHA-256 digests, and `build_review_report` producing deterministic `nova.agent-review-report/0.1` panels with unique reviewers/models, quorum, pairwise disagreement, cross-model flags, and fail-closed decisions (`approved`/`rejected`/`needs_resolution`/`insufficient_reviews`); 11 tests in `tests/test_agent_review.py`; design in `docs/design/agent-review.md`. · المراجعة العدائية واختلاف النماذج: يعرّف `src/nova/agent_review.py` سجلات `nova.agent-review/0.1` مع فرض استقلال المراجع عن المؤلف في الوكيل والنموذج وقواعد اتساق الحكم مع الملاحظات وبصمات SHA-256، وتنتج `build_review_report` تقارير `nova.agent-review-report/0.1` حتمية بعدد المراجعين والنماذج والقرارات المغلقة افتراضياً.

- 2026-12-31: U14-6 agent skills that require code, tests, and evidence: `src/nova/agents/skills.py` defines closed `nova.agent-skill/0.1` manifests (built-ins `close-task`, `fix-bug`, `add-feature`) and `nova.agent-evidence-packet/0.1` packets over validated agent artifacts; `check_evidence_packet` fails closed unless code, passing tests (no failures, meeting `minTestsPassed`), and proof/receipt evidence are present, returning a canonical `nova.agent-evidence-report/0.1`; 12 tests in `tests/test_agent_skills.py`; design in `docs/design/agent-skills.md`. · مهارات الوكلاء التي تتطلب شيفرة واختبارات وأدلة: يعرّف `src/nova/agents/skills.py` بيانات مهارات مغلقة `nova.agent-skill/0.1` (المهارات المدمجة `close-task` و`fix-bug` و`add-feature`) وحزم أدلة `nova.agent-evidence-packet/0.1` مبنية على عناصر وكيل مُتحقق منها؛ وترفض `check_evidence_packet` الإغلاق ما لم توجد الشيفرة واختبارات ناجحة بلا فشل تستوفي `minTestsPassed` ودليل من نوع proof أو receipt، وتعيد تقرير `nova.agent-evidence-report/0.1`؛ 12 اختباراً في `tests/test_agent_skills.py` وتصميم في `docs/design/agent-skills.md`.

- 2026-12-31: U18-4 governance and security response processes: `docs/standards/governance.md` defines format identifier/versioning rules, maturity levels (`draft`/`candidate`/`stable`/`deprecated`/`retired`), compatibility and deprecation/removal windows (90 days + two minor releases or one major release), and the RFC lifecycle/states/template; `docs/standards/security-response.md` defines private reporting, severity response targets, coordinated disclosure (default 90 days), advisory/post-incident handling, secret/supply-chain rules, and safe harbor; 9 contract tests in `tests/test_governance_processes.py`. · عمليات الحوكمة والاستجابة الأمنية: يعرّف `docs/standards/governance.md` قواعد تعريف الإصدارات والتوافق ومستويات النضج ونوافذ الإهمال (90 يوماً وإصداران ثانويان أو إصدار رئيسي) ودورة RFC وحالاته وقالبه؛ ويعرّف `docs/standards/security-response.md` الإبلاغ الخاص ومستهدفات الاستجابة حسب الخطورة والكشف المنسق (90 يوماً افتراضياً) والتعامل مع الأسرار وسلسلة التوريد والملاذ الآمن؛ مع 9 اختبارات في `tests/test_governance_processes.py`.

- 2026-12-31: U14-7 agent benchmark harness vs source-code baselines: `benchmarks/agent-benchmarks/agent_benchmarks.py` + `run_benchmark.py` evaluate preregistered `nova.agent-benchmark/0.1` manifests and closed `nova.agent-benchmark-trial/0.1` records over the complete paired `nova` vs `source` matrix, failing closed on missing/duplicate/foreign cells and reporting token cost, validity, correctness, task completion, repair rate/success, paired deltas/outcomes, per-task rows, and canonical report digests (`nova.agent-benchmark-report/0.1`, `authenticated: false`, `formal_proof: false`); 11 tests in `tests/test_agent_benchmarks.py` including CLI runs; only a labelled synthetic fixture ships (no empirical model results claimed); protocol in `benchmarks/agent-benchmarks/README.md`. · منصة قياس أداء الوكلاء مقابل خطوط الأساس البرمجية: تقيّم `benchmarks/agent-benchmarks/agent_benchmarks.py` و`run_benchmark.py` بيانات `nova.agent-benchmark/0.1` وسجلات `nova.agent-benchmark-trial/0.1` المغلقة على المصفوفة الكاملة المقترنة `nova` مقابل `source`، وترفض النقص أو التكرار فوراً وتقيس كلفة الرموز والصلاحية والصحة وإتمام المهمة ومعدل الإصلاح والفروق المقترنة ونتائج كل مهمة وبصمات التقارير؛ مع 11 اختباراً في `tests/test_agent_benchmarks.py` ولا توجد نتائج نماذج حقيقية مزعومة (عينة تركيبية موسومة فقط).

- 2026-12-31: U13-2 dependency-aware scheduler and effect-aware ordering: `src/nova/scheduler.py` computes deterministic dependency-aware topo order (Kahn, smallest-id, precondition-root closure first), dependency-safe parallel waves, and effect-ordering conflict checks for same-effect nodes without an explicit dependency chain; `schedule_graph`/`schedule_module` emit `nova.schedule/0.1` plans and fail closed on cycles/unknown refs/bad shapes/conflicts (analysis-only, compatible with `core.OP_EFFECTS`; Core order parity pinned by test). 14 tests in `tests/test_scheduler.py`. · مجدول واعٍ بالاعتماديات وترتيب التأثيرات: يحسب `src/nova/scheduler.py` ترتيباً طوبولوجياً حتمياً (Kahn مع أولوية جذور الشروط المسبقة)، وموجات تنفيذ متوازية آمنة اعتمادياً، وفحص تعارض التأثيرات المتشابهة دون سلسلة اعتماد صريحة؛ ويصدر `schedule_graph`/`schedule_module` خطة `nova.schedule/0.1` ويرفض الدورات/المراجع المجهولة/الأشكال الخاطئة/التعارضات بشكل fail-closed (تحليل فقط، متوافق مع `core.OP_EFFECTS`).

- 2026-12-31: U18-2 public conformance suites and reference vectors: `conformance/public/manifest.json` (`nova.public-conformance/0.1`) indexes the public valid/invalid/property/compatibility-baseline suites (148 reference vectors total) with explicit MIT open-terms notice (`LICENSE`); `conformance/public/README.md` documents use and scope; `tests/test_public_conformance.py` (4 tests) verifies manifest shape/open terms, exact coverage of actual suite files, referenced-file stability, and runnable smoke via `nova.conformance.load_cases`. · أجنحة المطابقة العامة ومتجهات المرجع: يفهرس `conformance/public/manifest.json` (`nova.public-conformance/0.1`) أجنحة valid/invalid/property/compatibility-baseline (148 متجهاً) مع إشعار شروط مفتوحة MIT (`LICENSE`)، ويوثق `conformance/public/README.md` الاستخدام والنطاق، وتثبت `tests/test_public_conformance.py` الشكل والشروط المفتوحة والتغطية الكاملة للملفات وتشغيلها عبر `nova.conformance.load_cases`.

- 2026-12-31: U13-6 determinism and numerical tolerance policy per operation: `nova.numeric` exposes machine-readable `nova.determinism-policy/0.1` (`determinism_policy()` / `operation_policy()`) covering all 51 `NUM_OPS` with per-family rules (IEEE-754 binary64, roundTiesToEven primitives, no NaN/Inf, `math.fsum`/rational fallbacks, SplitMix64 seed/rejection/Fisher-Yates, add-one permutation p-value with `TIE_RTOL=1e-12`, exact integer/rational Fisher/chi-square, deterministic simulation/split families). Doc: `docs/determinism-policy.md`; 6 tests in `tests/test_determinism_policy.py`; existing numeric tests unchanged (40 OK). · سياسة الحتمية والتسامح العددي لكل عملية: يعرّف `nova.numeric` سياسة قابلة للقراءة آلياً `nova.determinism-policy/0.1` تغطي كل عمليات `NUM_OPS` (51) مع قواعد لكل عائلة (binary64، منع NaN/Inf، fsum/بدائل دقيقة، SplitMix64، p-value بإضافة واحد مع `TIE_RTOL=1e-12`، حساب صحيح/كسري لـ Fisher/chi-square). توثيق `docs/determinism-policy.md` و6 اختبارات بدون تغيير سلوك numeric القائم.

- 2026-12-31: U12-5 formal semantics for a stable Core subset: `docs/formal/core-semantics.md` (`nova.core-semantics/0.1`) specifies operational semantics for a deterministic pure Core v0 subset (closed shape, DAG/topological evaluation, const/input/bool/select, i32 checked+wrapping+compare, error codes, purity/capability rule, determinism statement; explicitly not mechanized proof). `tests/test_formal_semantics.py` (7 tests) pins the documented rules with executable module cases. · دلالات تشغيلية رسمية لمجموعة Core مستقرة: يحدد `docs/formal/core-semantics.md` قواعد مجموعة فرعية حتمية نقية (بنية مغلقة، تقييم DAG/ترتيب طوبولوجي، const/input/bool/select، حساب i32 checked/wrapping/mقارنات، أكواد الأخطاء، قاعدة النقاء/القدرات، ونص الحتمية) مع 7 اختبارات تنفيذية تثبت القواعد الموثقة.

- 2026-12-31: U13-3 CPU parallel execution and race detection: `src/nova/parallel.py` executes dependency-safe scheduler waves with bounded `ThreadPoolExecutor` parallelism for independent nodes (`execute_parallel`/`execute_graph_parallel`), deterministic result/error selection, and fail-closed race detection (`detect_data_races`/`assert_race_free`) for effect-order conflicts, duplicate node/output/wave scheduling, and runtime result-slot collisions; 9 tests in `tests/test_parallel_runtime.py` (includes barrier-proven parallel wave). · تنفيذ متوازٍ على CPU وكشف سباقات: ينفّذ `src/nova/parallel.py` موجات scheduler المستقلة بتوازي محدود (`ThreadPoolExecutor`) مع جمع نتائج/أخطاء حتمي، ويرفض fail-closed تعارضات ترتيب التأثيرات وتكرار العقد/الجدولة/فتحات النتائج؛ 9 اختبارات في `tests/test_parallel_runtime.py`.
