# Roadmap reconciliation audit (U0-2)

**Date:** 2026-12-29
**Scope:** Reconcile README, legacy roadmap, specs, support matrix, threat model, and FINDINGS.md.
**Baseline:** `main` at `1e8694a679ad69f111b479ab0bdbccba9276a081` (2026-12-29 point-in-time snapshot after PRs #438, #441, #440 and #439).
**Dependency note:** U0-1 was merged in PR #400 (merge commit `f5ae29ac`) before this refreshed reconciliation. Its review artifact is now present on `main`; its stated limitations remain explicit.

## Method

- Compared status/feature claims across `README.md`, `FINDINGS.md`, `docs/roadmap.md` (legacy), `docs/ROADMAP-UNIVERSAL.md` (strategic authority), `docs/ROADMAP-PROGRESS.md`, `docs/support-matrix.md`, `docs/THREAT_MODEL.md`, `spec/NOVA-IR-v0.1.md`, and `docs/spec/*.md`.
- Spot-checked claims against code/tests present on `main` (`web/nova-verify.mjs`, `src/nova/numeric.py`, `src/nova/obs.py`, `src/nova/archive.py`, `tests/test_obs.py`, `tests/test_archive_bridge.py`).
- Did not edit `spec/` or `docs/spec/`.

## Inconsistencies found and fixed

| Area | Inconsistency | Evidence | Fix |
|---|---|---|---|
| `docs/support-matrix.md` Track S row | Browser row said `PRNG-dependent permutation/bootstrap/scan/power/MDE unsupported`, contradicting merged S2-5 browser parity (power/MDE supported, bounded) and the S2-5 section below. Also omitted browser-supported deterministic rank/corr/var-sample/std-sample/append/cohens_d/scan ops listed elsewhere. | `web/nova-verify.mjs` contains `core.stats.power.two_proportion` / `core.stats.mde.two_proportion`; THREAT_MODEL and support-matrix S2-5 section already documented browser support. | Updated the Track S table row to list deterministic browser-supported ops and bounded seeded power/MDE (5,000,000-unit replay cap); kept permutation/bootstrap unsupported. |
| `docs/support-matrix.md` categorical-stats paragraph | Paragraph said "PRNG-dependent statistics (including `bootstrap_ci.median`) remain unsupported in the browser" without the S2-5 power/MDE exception, contradicting THREAT_MODEL and S2-5 section. | Same code evidence as above; THREAT_MODEL already states bounded seeded power/MDE supported in browser. | Qualified the paragraph: power/MDE supported (bounded seeded, same limits/cap); other PRNG-dependent permutation/bootstrap/scan resampling remain unsupported. |
| `docs/roadmap.md` (legacy) Explorer section | Status claimed "NOVA-side reader not implemented" and left reader/bridge unchecked, but NOVA has `nova.obs.read_archive` and archive execution/receipt/replay bridge with tests. | `src/nova/obs.py`, `src/nova/archive.py`, `tests/test_obs.py`, `tests/test_obs_resource_limits.py`, `tests/test_archive_bridge.py` exist; `from nova.archive import execute_archive_graph, receipt_to_archive` imports on `main`. | Marked reader/bridge as implemented (partial) with evidence pointers; kept "round-trip fixtures exported by Explorer" unchecked (Explorer-side fixture/export still needed). |
| `docs/roadmap.md` (legacy) "Immediate next milestone" | Listed parser as next work, but parser already exists (README/spec/support-matrix/Stage 1). | `src/nova/parser.py` exists; Stage 1 section already marks parser done; README states limited NOVA Text authoring syntax. | Re-labeled section as historical/completed-superseded and pointed active planning to `ROADMAP-UNIVERSAL.md` / `ROADMAP-PROGRESS.md`. |

## Consistency checks (no change needed)

| Area | Check | Result |
|---|---|---|
| README status vs support-matrix/THREAT_MODEL | README states experimental v0.1 prototype, browser verifier narrower supported subset, explicit executor limits, no formal proof/sandbox/production claims. | Consistent with `docs/support-matrix.md` and `docs/THREAT_MODEL.md`. |
| FINDINGS vs support-matrix | S2-3/S2-5 browser parity entries describe bounded/partial browser support; no claim of WASM or PRNG bootstrap/permutation browser support. | Consistent after support-matrix fixes. |
| THREAT_MODEL browser claims | Mentions bounded seeded power/MDE supported, bootstrap/permutation/scan unsupported, 5,000,000-unit replay cap. | Consistent with code and support-matrix S2-5 section. |
| Legacy roadmap authority | `docs/roadmap.md` header defers strategic authority to `ROADMAP-UNIVERSAL.md` and implementation status to code/tests/support-matrix/FINDINGS. | Consistent. |
| Specs vs docs | `spec/NOVA-IR-v0.1.md` remains the v0.1 IR spec draft; `docs/spec/*` contain design/contract docs (including partial/draft S4-2/S3-2/typed-stream-tensor contracts). README/support-matrix do not claim these drafts are fully implemented. | No contradiction found; no spec edits required. |
| ROADMAP-PROGRESS vs roadmap/universal | Progress ledger is a snapshot with explicit status vocabulary and baseline SHA; it does not claim universal roadmap items complete except where noted. | Consistent as a ledger; universal roadmap remains strategic authority. |

## Updated main evidence and separate open work

- **U0-1 dependency resolved:** PR #400 merged the content-level review artifact `docs/audit/repository-content-review.md` at merge commit `f5ae29ac`. Its inventory and review limits are retained; this document does not overstate it as a line-by-line semantic proof of every test.
- **S3-2 historical baseline clarified:** the contract text was written on 2026-12-25 and its "no bytes/File.Read" baseline describes that date. Current main has a bytes value type and the scoped File.Read implementation in `src/nova/files.py`, `src/nova/core.py`, `src/nova/pybackend.py` and `tests/test_file_audio_effects.py`. Audio.Read remains unimplemented; C8 scope/expiry/handle lifecycle decisions remain open.
- **Native AOT status reconciled:** PRs #413 and #414 add a C11 bootstrap compiler for scalar `i32`/bool and a conformance adapter. This is a restricted experimental subset, not a general compiler, stable ABI or sandbox.
- **Explorer-exported round-trip fixtures:** still a separate open S4-2 interoperability item. Its status is recorded as partial and does not block documentation reconciliation.
- **WASM matrices:** interpreter/compiled-Python/browser matrix operations exist; WASM deliberately rejects f64 and arrays pending a reviewed memory/array ABI. This remains a distinct S1-4 implementation item, not a documented capability.
- **Spec discipline:** normative specs were reviewed as dated/draft contracts; no unreviewed semantic or wire-format decision was introduced by this reconciliation.

## Current-main evidence snapshot

- **U2-3 and U2-6:** PR #441 corrected their stale CI-pending notes using run [52590030253](https://github.com/md1god/NOVA/actions/runs/52590030253): Python 3.10/3.12/3.13 unit/conformance/receipt/browser steps and f64 oracle x64/ARM64 passed. The bounded-scalar/control-flow and NOVA Text v0.1 lowering scopes remain explicitly limited.
- **U2-5:** PR #439 merged the LSP input-boundary and output-diagnostic hardening. Run [52600827380](https://github.com/md1god/NOVA/actions/runs/52600827380) passed 1,480 tests on each of Python 3.10/3.12/3.13, both f64 oracle architectures, the read-only PR security audit and GitGuardian. The feature remains a partial LSP slice; workspace indexing/completion/refactoring/debugger support is not claimed.
- **U2-7:** PR #440 merged bounded host-side refinement-value primitives. Run [52599099578](https://github.com/md1god/NOVA/actions/runs/52599099578) passed Python 3.10/3.12/3.13 and f64 x64/ARM64. The types are not integrated into Core Graph, NOVA Text or cross-backend input validation; U2-7 remains partial.
- **U3-2:** PR #442's borrow-state contract hardening passed run [52602620671](https://github.com/md1god/NOVA/actions/runs/52602620671): 1,484 tests on Python 3.10/3.12/3.13, f64 x64/ARM64, security audit and GitGuardian. It remains a contract model, not runtime borrow checking.
- **S2-5:** the 2026-12-30 main commit `1e8694a` adds exact Fraction-based Fisher power calibration and seeded calibration vectors; latest main CI runs [52686467432](https://github.com/md1god/NOVA/actions/runs/52686467432) and [52685257598](https://github.com/md1god/NOVA/actions/runs/52685257598) succeeded. This is calibration evidence, not WASM parity.
- **S3-2:** PR #428's documentation regression correction passed run [52584574256](https://github.com/md1god/NOVA/actions/runs/52584574256) on Python 3.10/3.12/3.13 and both f64 oracle architectures. This verifies the documentation assertion correction, not additional File.Read runtime scope. Audio.Read and broader C8 lifecycle semantics remain open.
- **S2-1:** PR #438 repaired the findings ledger using the already merged cancellation evidence from PR #434. Execution-scope capability cleanup remains opt-in; intermediate Python memory is still managed by Python GC and Browser/WASM parity is not claimed.
- **Autopilot:** the workflow remains active/hourly, but scheduled run [52528623715](https://github.com/md1god/NOVA/actions/runs/52528623715) failed provider preflight before starting a task: only 1/17 models was usable against the required 3-model author-plus-two-reviewer quorum. This is an external capacity/configuration blocker; no review gate was weakened.
- **Ledger boundary:** this snapshot is a documentation/status reconciliation, not the full item-by-item roadmap refresh. `docs/ROADMAP-PROGRESS.md` still records that broader refresh as outstanding.

## Status

STATUS: complete (U0-1 is merged; current documentation claims have been reconciled; separate unfinished implementation items remain explicitly partial or blocked).
