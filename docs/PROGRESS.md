# PROGRESS (resumable)

Updated: 2027-01-02 (autonomous run)

## Main
- Hardening merged: #694 #695 #696 #698 #699 #700 #702.
- Self-hosting/emulator/mobile merged: #705 #706 #707 #708 #709 #710 #711 #712 #713.
- Follow-ups/docs merged: #714 #715 #716 #717 #718.
- Hardening follow-ups merged: #719 #720 #721.
- U15 text-feature slices merged: #723 #724.

## Merged hardening (this run)
- #694 fix(wasm): reject negative/bool uleb128 input — repro: _uleb(-1) hung (exit 124). Suite Ran 2307 EXIT:0.
- #695 fix(deployment): enforce zip limits in verify_package — repro: no entry/count/size bounds. Suite Ran 2308 EXIT:0.
- #696 fix(packages): validate resolved payload name/version — repro: tampered payload returned wrong name/version. Suite rerun Ran 2307 EXIT:0.
- #697 docs: PROGRESS/AUDIT-BACKLOG.
- #698 fix(supply-chain): verify lock digest before provenance — repro: tampered lock_sha256 accepted. Suite Ran 2308 EXIT:0.
- #699 fix(core): reject oversized inline module before UTF-8 encode — repro: size checked only after encode. Suite Ran 2310 EXIT:0.
- #700 fix(text): route ref-arm match helper through pending_helper_graphs. Suite Ran 2310 EXIT:0.
- #701 docs: progress/backlog update.
- #702 fix(text): avoid __ret node-id collision in match/handle helpers — repro: graph input named __ret collided. Suite Ran 2314 EXIT:0.
- #714 fix(text): loop helper ret id until unused (#702 follow-up) — repro: graph inputs __ret and __ret_2 collided with fallback __ret_<len> in match/decide and handle helpers; `_helper_ret_id` loops to unused id across all four sites; tests use `__ret`+`__ret_2`. Suite Ran 2318 EXIT:0.
- #719 fix(text): inlined fn locals / handle prelude names now use `_helper_local_id` loop — repro: caller node `call__tmp` collided with intermediate local `tmp` (`duplicate node id call__tmp`); tests in `test_text_fn.py` + `test_text_typed_errors.py`. Suite Ran 2320 EXIT:0.
- #720 fix(text): enum variant declarations require i32 — repro: `x: i64 = E.A` / `x: f64 = E.A` parsed and executed; parser now rejects non-i32. Suite Ran 2321 EXIT:0.
- #721 fix(text): fail-guard `when <cond> fail` condition must be bool at parse; added regression that fails-fn bodies cannot read caller nodes (scope-leak audit not reproduced). Suite Ran 2323 EXIT:0.

## Merged U15/U16/mobile slices (all CI green + full suite EXIT:0 before merge)
- #705 docs: U15 self-hosting compiler-subset proposal.
- #706 U15-1 slice: Rust compiler subset v0 (`bootstrap/compiler_rs/`) compiles `bootstrap/nova/core_subset.nova` to canonical graph JSON; test executes it via reference runtime. Suite Ran 2315.
- #707 mobile: minimal Android demo project + phone install steps + emulator workflow template. Suite Ran 2314.
- #708 U16 slice: minimal AArch64 QEMU bare-metal prototype printing `NOVA_QEMU_OK` over UART + workflow template. Suite Ran 2316.
- #709 U15-1/3/5 slice: bootstrap stage3 compiles subset via Rust compiler, executes emitted graph, compares expected outputs. Suite Ran 2315.
- #710 U15-5 slice: cross-runner bootstrap compare workflow template + evidence requirements doc. Suite Ran 2316.
- #711 mobile: prebuilt debug APK `mobile/android/dist/nova-demo-debug.apk` (SHA-256 `5a0b078bfa3d40db4b9fa684259337710391f2525fa1366688a1dbb1ba344d71`) + README direct download/install steps + BUILD-EVIDENCE. Built in Codespace (JDK 17, Gradle 8.7, SDK 34); `aapt`/`apksigner` verified; installed and launched on a local Android 10 (API 29, x86_64) emulator (`MainActivity` resumed). Suite Ran 2316.
- #712 U16-2 slice: AArch64 exception vector table + `SVC #0` handling (`VBAR_EL1`, Current EL SPx sync, `ERET`) in the QEMU prototype; serial output `NOVA_SVC_BEFORE`, `NOVA_SVC_OK`, `NOVA_QEMU_OK`. Built with aarch64-linux-gnu-gcc, ran under QEMU 8.2.2, test passed in Codespace. Suite Ran 2316.
- #713 docs: PROGRESS/BLOCKED/U15 proposal/U16 change notes/BUILD-EVIDENCE local emulator evidence. Suite Ran 2316 EXIT:0.
- #714 fix(text): helper ret id loops until unused, covering match arm/decide/arm graph and handle helper; regression with inputs `__ret` and `__ret_2`. Suite Ran 2318 EXIT:0.
- #715 ci(android): emulator template installs APK (`adb install -r`), launches `com.nova.demo/.MainActivity` (`am start -W`), verifies running (`pidof`) and resumed activity (`dumpsys`). YAML parsed/asserted. Actions run evidence later green via #742 workflow on main (`.github/workflows/ci-android-emulator.yml`, run 53334604568). Suite Ran 2318 EXIT:0.
- #716 docs: refresh stale README/FINDINGS SHAs and pending-PR lines; mark `__ret` collision fixed in AUDIT-BACKLOG. Suite Ran 2318 EXIT:0.
- #717 docs(android): correct BUILD-EVIDENCE date to 2027-01-02 (APK built 05:57 UTC). Suite Ran 2318 EXIT:0.
- #718 docs: PROGRESS/main through #717 + remaining 2026-01-02 date fixes. Suite Ran 2318 EXIT:0.
- #719 fix(text): collision-proof helper local id loop for fn inline/handle prelude. Suite Ran 2320 EXIT:0.
- #720 fix(text): reject non-i32 enum variant declarations. Suite Ran 2321 EXIT:0.
- #721 fix(text): bool fail-guard validation + fails-fn scope regression. Suite Ran 2323 EXIT:0.

## Evidence / limits (do not mark complete without full evidence)
- U15-1/2/3/4/5 remain PARTIAL: Rust subset compiler v0 + bootstrap compare stages + cross-runner workflow template exist. #723/#724 added bounded runtime loops over str/bytes and bounded str/bytes ops needed by compiler work; file input/records/variants already exist. Still missing: a real NOVA-in-NOVA compiler subset program (U15-2), build-with-it evidence (U15-3), rebuild-with-built-compiler + compare (U15-4), and executed Linux/macOS/Windows CI comparison (U15-5 blocked by workflow move). No fake compiler artifact was added.
- U16-1..U16-5 remain PARTIAL: minimal AArch64 QEMU prototype now has startup, linker script, UART device access, vector table and SVC round-trip with real QEMU execution evidence locally; no CI job executed yet, no kernel/scheduler/filesystem/userland.
- Mobile: prebuilt APK delivered and local emulator launch verified; emulator template now genuinely installs, launches, and checks the app (not just `adb devices`), but the GitHub Actions emulator job/artifact has still not been executed because `.github/workflows/*` cannot be pushed with current token. Template: `mobile/android/ci-android-emulator.yml`.
- Workflow templates waiting for maintainer move into `.github/workflows/`: `mobile/android/ci-android-emulator.yml`, `embedded/qemu-aarch64/ci-qemu.yml`, `tools/ci-bootstrap-compare.yml`.
- QEMU CI/local evidence recorded in `docs/changes/U16-1.md`, `U16-2.md`, `U16-3.md`; APK evidence in `mobile/android/BUILD-EVIDENCE.md`.
- No tests weakened; no spec edits; no secrets/payments/cloud resources.

## U15 text-feature slices (this run)
- #723 feat(u15): `core.loop.fold` now accepts bounded `str`/`bytes` state in reference interpreter + Python backend (arrays/capabilities/contracts/nested loops still rejected; WASM/browser remain scalar-only). Enables runtime scanning over bytes/strings with explicit index state; `repeat` remains parse-time macro. Targeted tests: 54 passed (`test_text_runtime_loops`, `test_loops`, `test_text_grammar`, `test_text`, `test_wasm_support_docs`). CI green.
- #724 feat(u15): bounded pure string/bytes ops: `core.str.len/concat/get/slice/from_i32/parse_i32/from_bytes`, `core.bytes.from_str` (strict UTF-8, explicit bounds, fail-closed). Operation passports/support matrix/feature manifest regenerated. Targeted tests: 28 passed + support-matrix/feature-manifest/wasm-support checks. CI green.
- Already present (verified, no PR needed): NOVA Text file input (`capability ...: File.Read` + `core.file.read.bytes(... ) using ...`), records/structs, enums/match, failable fn/handle. Bounded collections for current compiler-subset needs are covered by `bytes`/`str` values + indexing/length/slice ops + loop state.
- Not done (honest): general mutable/growable collection type, payload-carrying variants, and a NOVA-in-NOVA compiler (U15-2/3/4). See BLOCKED.

## U15 compiler/bootstrap slices (#725 onward, PARTIAL)
- #726 merged: stage-1 NOVA subset tokenizer (bootstrap/nova/compiler_subset.nova, single core.loop.fold char state machine) + Rust --tokenize; byte-for-byte for supported module/graph/end cases (incl. non-fixture).
- #727 merged: tokenizer extended to input/const/call/out (incl. negative i32/bool, refs/args); byte-for-byte incl. non-fixture + bootstrap/nova/core_subset.nova.
- #728 merged: comments/empty-lines + result envelope ({"ok":[...]} / {"err":{...}}) for accepted/rejected comparisons.
- #729 merged: Rust subset compiler/tokenizer rejects duplicate arg names, i32 range overflow/underflow, no graph, unclosed graph; NOVA tokenizer matches missing-module/missing-graph/unclosed-graph envelopes; shared rejection list in tests/test_compiler_subset_rejections.py.
- #730 merged: removed stale main-SHA/PR snapshot lines from README.
- #731 merged: CRLF/empty-arg/multi-graph tokenizer coverage/fix; byte-for-byte NOVA-vs-Rust.
- #733 merged: NOVA tokenizer rejects extra closing } and empty input with byte-for-byte Rust envelope; rejection tests compare byte-for-byte.
- #734 merged: hardening (providers exact api_key_env allowlist, https+hostname/port validation, reject model //..; governance case-insensitive protected paths; packages non-object JSON -> NovaError; ffi/python deepcopy after validation).
- #736 merged (28f8515): reject duplicate graph value names after lowering (no shadowing) + post-lowering duplicate-id check (catches generated-name collisions, e.g. match-handle names); regression tests. O(1) seen_ids tracking avoids quadratic parse scan.
- #737 merged: custom providers fail closed when no api_key_env allowlist (no env read).
- #738 merged (e627982): bootstrap/nova/compiler_subset_graph.nova (single core.loop.fold char state machine) emits canonical nova.graph JSON for const-only subset (module/graph/const i32/bool/out), byte-for-byte vs Rust incl. non-fixture. Rejection parity (same error string as Rust, no partial/malformed JSON) for: missing module header, missing graph, unclosed graph, extra }, empty input, invalid name char (quote/backslash), unsupported const type, invalid bool/i32 literal, invalid out. Shared rejection list + differential mutation tests pass. duplicate-arg and i32-range remain PENDING for graph compiler (also pending for NOVA tokenizer).
- #740 merged (c0dfa3b): moved U15 FINDINGS line to root FINDINGS.md.
- #741 merged (9f2e9ff) / #743 merged (8e7c2bf): docs/PROGRESS.md hygiene (control chars/split line).
- #742 merged (0d77718): owner-approved workflow templates moved into `.github/workflows/` (android-emulator, qemu-aarch64-prototype, bootstrap-compare) with pull_request paths fixed, actions pinned by SHA, bootstrap compare writes `--out bootstrap-report.json` and fails if missing. PR/workflow-dispatch evidence (green): android-emulator 53334604568, qemu-aarch64-prototype 53334604503, bootstrap-compare 53334604576 (ubuntu/windows/macos). Main tests after #742: 53335890419 success.
- Still missing for U15: tokenizer/compiler rejection parity for duplicate args + i32 range (small bounded op/handling), graph inputs/op-calls/outputs in NOVA compiler, NOVA-in-NOVA compiler program, build/rebuild/compare evidence (U15-3/4). **U15 remains PARTIAL (no rebuild-and-compare).**

## Hardening status
- Reproduced/fixed/merged: wasm uleb negative, deployment zip limits, packages resolve name/version, supply_chain lock_sha256 trust, core early size guard, text ref-arm pending helpers, text `__ret` (#714) and `name__local` (#719) collisions, enum variant non-i32 (#720), fail-guard non-bool (#721).
- Not reproduced/changed (recorded): core.load_module string-path reads file (CLI depends, by-design risk); text.py handle/fails scope leak not reproduced (fails-fn body rejects caller refs; regression in #721). See `docs/AUDIT-BACKLOG.md`.

## Roadmap
- Remaining partial tasks listed by `tools/roadmap_progress.py`; no task marked complete without full evidence.
- External/hardware/independent-party items listed in `docs/BLOCKED.md`.
- GPU evidence notebook: `docs/colab/gpu_benchmarks.ipynb` (needs human-run output; does not close GPU tasks).

## Resume
1. Maintainer moves workflow templates into `.github/workflows/` to get real Actions evidence for Android emulator, QEMU boot, and Linux/macOS/Windows bootstrap compare.
2. U15-2 next: implement a real (non-hardcoded) NOVA compiler subset in `bootstrap/nova/` that parses the documented subset and emits canonical JSON; prove by compiling `bootstrap/nova/core_subset.nova` and comparing to Rust compiler / reference execution. Then U15-3/4 build/rebuild/compare.
3. U16: extend QEMU prototype (IRQ/timer, memory map, minimal scheduler) with runnable tests; keep PARTIAL until CI + full acceptance evidence.
4. Pick any small software-closeable partial roadmap slice with concrete failing/negative test or verifiable artifact; one PR per task/file; CI green before merge.
5. Do not weaken tests; no spec edits; no secrets/payments/cloud resources.
